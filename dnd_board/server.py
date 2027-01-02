from __future__ import annotations

import json
import asyncio
from copy import copy, deepcopy
from dataclasses import asdict, fields, replace
from functools import partial, wraps
from io import BytesIO
from pathlib import Path
from time import time_ns
from typing import Any, Literal
from uuid import uuid4

from starlette.requests import HTTPConnection
from starlette.websockets import WebSocketState
from fastapi import Depends, Body, FastAPI, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pillow_heif import register_heif_opener
from pydantic import BaseModel, Field, StrictBool, StrictFloat, StrictInt

from dnd_board.application import escape_saves, held_gear, initiative, sleep
from dnd_board.application import assistance, arcane_hand, repeated_attacks, conjured_weapons, defenses, dodge, falling, flurry, held, hit_restrictions, inventory_service, movement, opportunity, patient_defense, protections, ready, riding, step_wind, sustained_areas, timed_spells, unarmed, weapon_bonds
from dnd_board.application.marks import MarkAction, change_mark
from dnd_board.application import breathing, burning, ice, thin_ice, declarations, exposure, supplies, flask, ground_oil, lighting, check_equipment, scrap, tinderbox, utilize, volley, weapon_range
from dnd_board.application.declarations import Kind
from dnd_board.application.campaign_state import MAX_SHORT_REST_TARGET, ActionPolicy, CampaignEvent, CampaignRuntime
from dnd_board.application.history import public_roll, public_subject, record_event
from dnd_board.application.room_state import (
    ActiveMaxHitPointIncrease,
    ActiveMaxHitPointReduction,
    Asset,
    Board,
    Campaign,
    DamageDefenseType,
    FogState,
    Player,
    PendingRest,
    RevealedArea,
    Room,
    Token,
)
from dnd_board.application.character_state_service import (
    CharacterStatePersistence,
    clear_death_saves,
    clear_active_concentration,
    active_concentration_status,
    conditions_for_exhaustion_level,
    reset_character_for_rest,
    remove_active_ongoing_effect,
    set_equipment_slot,
    update_condition_state,
    update_exhaustion_state,
    valid_equipment_slots,
)
from dnd_board.rules.shared.check_senses import CheckSenses
from dnd_board.application import hiding, improvised, influence, nearby
from dnd_board.application.action_service import (
    consume_circumstance,
    ActionOperations,
    ActionServiceError,
    SpellRollType,
    can_stabilize, create_first_aid_action, stabilize_sheet,
    create_ability_score_action, validate_ability_roll, validate_perception,
    create_death_saving_throw_action,
    create_ad_hoc_dice_action,
    check_bonus_strike, create_attack_action,
    create_sheet_entry_action,
    create_spell_attack_action,
    create_spell_damage_action,
    create_spell_simple_action,
    create_bound_weapon_spell_action,
    log_roll_note as log_action_note,
)
from dnd_board.application.sheet_projection import project_sheet
from dnd_board.application.persistence import (
    LoadedRoomSave,
    fog_to_dict,
    load_room as read_room_save,
    save_room as write_room_save,
    token_to_dict,
)
from dnd_board.application.resolution_service import (
    ResolutionOperations,
    ResolutionServiceError,
    StaleResolutionError,
    offer_volley_defense,
    resolve_pending_roll,
    resolve_turn_boundary_event,
    respond_to_prompt,
)
from dnd_board.application.progression_service import (
    ProgressionOperations,
    ProgressionServiceError,
    apply_progression_selection,
    level_character,
)
from dnd_board.application.campaign_repository import (
    CampaignPaths,
    active_campaign as find_active_campaign,
    campaign_asset_dir as find_campaign_asset_dir,
    campaign_save_dir as find_campaign_save_dir,
    existing_save_path as find_existing_save_path,
    get_campaign as find_campaign,
    humanize_name,
    load_party_manifest,
    normalize_party_member_id as normalize_repository_member_id,
    save_path as find_save_path,
    writable_party_manifest_path as find_writable_party_manifest_path,
)
from dnd_board.application.board_service import (
    BoardOperations,
    apply_token_radius_from_message as apply_radius_from_message,
    can_control_token as player_can_control_token,
    clear_scene as apply_scene_clear,
    default_token_radius as board_default_token_radius,
    delete_token as apply_token_deletion,
    is_dm as player_is_dm,
    is_redundant_reveal_area as reveal_is_redundant,
    load_asset_token as apply_asset_load,
    lock_token as apply_token_lock,
    max_token_radius as board_max_token_radius,
    move_token as apply_token_move,
    release_token as apply_token_release,
    reveal_fog as apply_fog_reveal,
    set_board as apply_board_selection,
    set_fog_mode as apply_fog_mode,
    set_token_radius as apply_token_radius,
    set_token_scene as apply_token_scene,
)
from dnd_board.application.encounter_service import (
    EscapeRoute,
    EncounterOperations,
    EncounterServiceError,
    adjust_encounter_resource,
    advance_turn as advance_encounter_turn,
    encounter_to_dict,
    end_encounter as stop_encounter,
    initiative_scores,
    roll_initiatives,
    resume_turn_transition,
    start_encounter as begin_encounter,
    update_encounter_order,
)
from dnd_board.rules import draft, journey, loads, rest_timing, vessels, weather
from dnd_board.application.rest_service import meditation_minutes, rest_name, apply_rest_grants, choose_rest_grant, prepare_rest, rest_ready_to_commit, visible_rest_prompts

from dnd_board.character_sheet import (
    Cover, cover_blocks,
    Precipitation, WeatherState,
    AbilityType,
    SkillType,
    CharacterSheet,
    PrintedInitiative,
    CircumstanceMode, D20Circumstance, D20TestType,
    ClassType,
    AttackKind,
    ConditionType,
    DamageType,
    DiceType,
    EquipmentSlot,
    HitPoints,
    PartyMemberConfig,
    PartyMemberSheet,
    PartyMember,
    PartyManifest,
    RollPayload,
    RollLogEntry,
    RollResolutionMode,
    RollResolution,
    ResolutionInterceptorPrompt,
    ResolutionInterceptorType,
    RestType,
    TimeEconomy,
    TokenKind,
    build_character_sheet,
    condition_adjusted_armor_class,
    condition_adjusted_speed_for_exhaustion,
    enum_value,
    enum_key,
    enum_label,
    effective_damage_resistance_list,
    party_manifest_from_dict,
    roll_payload_to_dict,
    roll_log_entry_to_dict,
    resolution_interceptor_prompt_to_dict,
    serialize_dataclass,
    sanitize_identifier,
)
from dnd_board.character_builder import (
    CharacterBuilderPayloadField,
    SUPPORTED_CLASS_TYPES,
    build_party_member_config,
    character_builder_options,
    character_builder_request_from_payload,
    payload_key,
)
from dnd_board.rules.progression import (
    parse_progression_choice_id,
)
from dnd_board.rules.shared.effects import (
    CollectionOperation,
    DamageDefenseType as RulesDamageDefenseType,
    EffectNodeId,
    OngoingEffectId,
)
from dnd_board.application.inspiration import award_targets, give_inspiration, queue_excess, visible_awards
from dnd_board.application.inspiration import available, finish_inspiration, offer_inspiration, single_die
from dnd_board.rules.shared.resources import (
    RESOURCE_DEFINITIONS,
    ResourceId,
    ResourceState,
    adjust_resource,
)
from dnd_board.application import inspiration_rest
from dnd_board.rules.rest import HitDieSpend, can_benefit_from_rest, validate_hit_die_spends
from dnd_board.rules.encounter import ActivationKind, EncounterParticipant, EncounterStatus
from dnd_board.rules.dying import DeathSaves

BOARD_WIDTH = 1200
BOARD_HEIGHT = 720
MAX_PLAYERS = 8
ROLL_HISTORY_LIMIT = 10
DEFAULT_CAMPAIGN_ID = "test-campaign"
CAMPAIGN_DIR = Path("campaigns")
SHARED_DIR = Path("shared")
BOARD_DIR = Path("boards")
PARTY_DIR = Path("party")
SHARED_ASSET_DIR = SHARED_DIR / "assets"
UPLOAD_DIR = Path("data/uploads")
LEGACY_SAVE_DIR = Path("data/saves")
SAVE_DIR = LEGACY_SAVE_DIR
MAX_AVATAR_BYTES = 10 * 1024 * 1024
MAX_AVATAR_PIXELS = 16_000_000
MIN_TOKEN_RADIUS = 8
MAX_TOKEN_RADIUS = 480
DEFAULT_TOKEN_RADIUS = 70
DEFAULT_TOKEN_COLOR = "#111827"
MIN_REVEAL_POINT_DISTANCE = 8
REVEAL_POINT_DISTANCE_RATIO = 0.22

register_heif_opener()
Image.MAX_IMAGE_PIXELS = MAX_AVATAR_PIXELS


async def guard_pending_roll(connection: HTTPConnection):
    """Serialize gameplay writes while an unresolved roll owns the next decision."""
    room_id = connection.path_params.get("room_id")
    if not room_id or connection.scope.get("method") in (None, "GET", "HEAD", "OPTIONS"):
        yield
        return
    room_id = sanitize_room_id(room_id)
    async with write_locks.setdefault(room_id, asyncio.Lock()):
        room = rooms.get(room_id)
        # A travel save survives restart, even before the first sheet GET.
        if room is None and existing_save_path(room_id).is_file():
            room = get_or_create_room(room_id)
        if room and room.rest_progress.marchSaves and connection.scope["endpoint"] not in (
            resolve_march, respond_to_save, respond_to_inspiration, respond_to_resolution_prompt,
        ):
            raise HTTPException(409, "Resolve extended travel saves first")
        if room and room.protection_choice and connection.scope["endpoint"] != choose_protection:
            raise HTTPException(409, "Finish the temporary HP choice first")
        if room and room.pending_inspiration and connection.scope["endpoint"] != respond_to_inspiration:
            raise HTTPException(409, "Finish the Heroic Inspiration decision first")
        if room and room.inspiration_awards and connection.scope["endpoint"] != respond_to_award:
            raise HTTPException(409, "Finish passing on Heroic Inspiration first")
        if room and room.pending_rest and connection.scope["endpoint"] not in (
            respond_to_rest_grant_prompt, respond_to_rest_dice, respond_to_inspiration,
        ):
            raise HTTPException(409, "Finish the rest before changing the party")
        if room and room.pending_save and connection.scope["endpoint"] != respond_to_save:
            raise HTTPException(409, "Finish the pending decision first")
        if room:
            hazard = next((p for p in room.pending_resolution_prompts.values() if p.sourceRoll.flaskThrower or p.sourceRoll.exposureAfterSave), None)
            if hazard and (connection.scope["endpoint"] != respond_to_resolution_prompt
                           or connection.path_params.get("prompt_id") != hazard.id):
                raise HTTPException(409, "Finish the pending saving throw first")
            landing = next((p for p in room.pending_resolution_prompts.values()
                            if p.sourceRoll.ridingSave or p.sourceRoll.jumpLandingSpent is not None or p.sourceRoll.fallFeet is not None), None)
            if landing and (connection.scope["endpoint"] != respond_to_resolution_prompt
                            or connection.path_params.get("prompt_id") != landing.id):
                raise HTTPException(409, "Finish the landing check first")
            check = next((p for p in room.pending_resolution_prompts.values()
                          if p.id in room.nested_checks or p.sourceRoll.firstAidTarget or p.sourceRoll.utilizeTask or p.sourceRoll.usedFootwear
                          or p.sourceRoll.usedCheckBonus), None)
            if check and (connection.scope["endpoint"] != respond_to_resolution_prompt
                         or connection.path_params.get("prompt_id") != check.id):
                raise HTTPException(409, "Finish the pending check first")
            reaction = next((p for p in room.pending_resolution_prompts.values()
                             if p.sourceRoll.attackKind in (AttackKind.OPPORTUNITY, AttackKind.READIED)), None)
            if reaction and (connection.scope["endpoint"] != respond_to_resolution_prompt
                             or connection.path_params.get("prompt_id") != reaction.id):
                raise HTTPException(409, "Finish the reaction attack first")
            hit = next((p for p in room.pending_resolution_prompts.values()
                        if p.interceptorType in (ResolutionInterceptorType.HIT_SPELL, ResolutionInterceptorType.HIT_DEFENSE)), None)
            if hit and (connection.scope["endpoint"] != respond_to_resolution_prompt
                        or connection.path_params.get("prompt_id") != hit.id):
                raise HTTPException(409, "Finish the on-hit spell decision first")
        if room and room.pending_cast and connection.scope["endpoint"] not in (
            respond_to_save, respond_to_inspiration, respond_to_resolution_prompt,
        ):
            raise HTTPException(409, "Finish the spell interruption first")
        if room and room.selection and connection.scope["endpoint"] not in (
            respond_to_save, respond_to_inspiration, respond_to_resolution_prompt, respond_to_award, choose_protection,
        ):
            raise HTTPException(409, "Finish the selected targets first")
        save = room.pending_save if room else None
        previous = room.pending_inspiration if room else None
        awards = tuple(room.inspiration_awards) if room else ()
        rulings = dict(room.circumstances) if room else {}
        yield
        room = rooms.get(room_id)
        if room and any(p.turn != declarations.turn(room) for p in room.proposals.values()):
            room.proposals = {k: p for k, p in room.proposals.items() if p.turn == declarations.turn(room)}
            await broadcast_sheet_state(room)
        if room and (previous is not room.pending_inspiration or save is not room.pending_save
                     or awards != tuple(room.inspiration_awards) or rulings != room.circumstances):
            await broadcast_sheet_state(room)


write_locks: dict[str, asyncio.Lock] = {}
app = FastAPI(dependencies=[Depends(guard_pending_roll)])
rooms: dict[str, Room] = {}
next_connection_id = 1


def decision_retry(room, endpoint, arguments, result, messages):
    """A completed generator cannot be advanced again. Keep its unpublished result
    for an identical retry under the room write lock, without replaying dice."""
    completed = {key: value for key, value in vars(room).items()
                 if key not in {"players", "tokens", "fog", "board_id", "next_token_number", "retry_decision"}}

    async def retry(handler, request_arguments):
        if handler is not endpoint or request_arguments != arguments:
            raise HTTPException(409, "Retry the same decision to finish saving")
        staged = copy(room)
        vars(staged).update(completed)
        staged.retry_decision = None
        try:
            save_room_to_disk(staged)
        except OSError as error:
            raise HTTPException(503, "Could not save. Retry the same decision") from error
        vars(room).update(completed)
        room.retry_decision = None
        for send in messages:
            await send()
        return result

    return retry


def correcting_pending_reaction(room: Room, args: dict) -> bool:
    # The DM can correct the responder's budget before they commit the Reaction.
    if enum_value(ResourceId, args.get("resource_id")) != ResourceId.REACTION:
        return False
    return any(
        prompt.ownerSheetId == args.get("participant_id")
        and prompt.interaction and prompt.interaction.activation == TimeEconomy.REACTION
        for prompt in room.pending_resolution_prompts.values()
    )


def awareness_changed(before, room):
    """An empty override from a routine hit need not refresh every sheet."""
    from dnd_board.rules.shared.condition_effects import unaware_of_surroundings

    if (before["condition_overrides"] == room.condition_overrides
            and before["suppressed_conditions"] == room.suppressed_conditions):
        return False

    def sensory_state(state):
        party = state["party"]
        conditions = dict(state["condition_overrides"])
        for index, member in enumerate(party.members if party else [], 1):
            if member.sheet and member.sheet.conditions:
                key = normalize_party_member_id(member.id, f"player-{index}")
                conditions.setdefault(key, member.sheet.conditions)
        return ({key for key, values in conditions.items()
                 if unaware_of_surroundings(values, state["suppressed_conditions"].get(key, []))},
                {(key, sense) for key, values in conditions.items()
                 for sense in (ConditionType.DEAFENED, ConditionType.BLINDED)
                 if sense in values and sense not in state["suppressed_conditions"].get(key, [])})

    return sensory_state(before) != sensory_state(vars(room))


def gameplay_checkpoint(endpoint):
    """Commit the action or resumed decision before publishing its outcome."""
    @wraps(endpoint)
    async def execute(room_id, *args, **kwargs):
        room = get_or_create_room(sanitize_room_id(room_id))
        if room.retry_decision:
            return await room.retry_decision(endpoint, (args, kwargs))
        approved = kwargs.pop("_approved", None)
        kind = action_kind(execute, kwargs)
        selection = None
        if kind:
            proposal, selection = await prepare_action(room, execute, kind, kwargs, approved)
            if proposal:
                return {"roomId": room.id, "proposal": proposal.public()}
        prompt = room.pending_resolution_prompts.get(sanitize_identifier(kwargs.get("prompt_id") or ""))
        resumes_check = execute is respond_to_resolution_prompt and prompt and prompt.id in room.nested_checks
        starts_hit = (execute is respond_to_resolution_prompt and prompt and
                      (prompt.interceptorType in (ResolutionInterceptorType.HIT_SPELL, ResolutionInterceptorType.HIT_DEFENSE) or room.pending_cast))
        casting = execute in (
            change_repeated_attack, change_conjured_weapon, change_area, cast_volley, hold_spell, release_spell, cast_protection, end_protection, end_movement_spell, choose_protection, cast_table_spell, update_mark, roll_sheet_spell_attack, roll_sheet_spell_damage,
            roll_sheet_spell_healing, roll_sheet_spell_temporary_hit_points, roll_sheet_spell_effect,
            roll_sheet_bound_weapon_attack,
        )
        starts_action = casting or execute in (take_hide, end_hide, take_influence) or execute in GEAR_THROWS or execute in (activate_inventory, set_fey_sight, adjust_hand, update_sheet_level, pour_oil, manage_oil, change_light, use_tinderbox, dry_coating, update_burning, report_intake, update_load, update_weather, update_thin_ice, update_ice, update_temperature, update_exposure, update_breathing, update_sleep, update_voice, update_submersion, change_footwear, resolve_fall, ride_mount) or execute in (choose_descent_rate, dismiss_timed_cast, dismiss_defense, set_action_policy, stabilize_character, give_first_aid, take_help, dismiss_help, correct_allies, change_weapon_bond, extinguish_self, take_dodge, take_patient_defense, take_step_wind, take_movement_action, travel, opportunity_attack, ready_action)
        helping = assistance.active(room.encounter)
        if execute is roll_sheet_ability_check and (
            room.rest_progress.stage or kwargs.get("requiresHearing") or kwargs.get("requiresSight") or kwargs.get("lightlyObscured") or room.weather or room.footwear
            or helping or kwargs.get("mapItem") or kwargs.get("crowbar") or kwargs.get("task") is not None
        ):
            starts_action = True
        protected = bool(any(scrap.active(room)) or room.footwear or tinderbox.active(room.encounter) or any(lighting.lamps(room)) or room.ground_hits or room.ground_oil or room.coatings or room.ice or room.burning or room.breathing or hit_restrictions.active(room.encounter) or room.knockouts or helping or dodge.actors(room.encounter) or defenses.actors(room.encounter)) or any(a.timed for a in room.active_concentrations.values())
        # An own-turn readied Attack can leave ordinary strikes after its declaration is gone.
        if room.encounter:
            protected = protected or any(
                action.key.kind in (ActivationKind.ATTACK_ACTION, ActivationKind.STRIKE_SEQUENCE)
                for state in room.encounter.participantStates for action in state.activeActions
            )
        if execute in (update_sheet_resource, set_short_rest_target, change_journey, resolve_march, advance_time, correct_rest_interval, rest_room_sheets,
                       respond_to_rest_grant_prompt, respond_to_rest_dice, respond_to_award):
            starts_action = True
        if (execute in (start_room_encounter, edit_room_encounter, advance_room_encounter,
                        end_room_encounter, adjust_room_encounter_resource)
                or (execute is roll_encounter_initiative and not kwargs.get("fixed"))):
            if not checkpoint_ready(room) and not (
                    execute is adjust_room_encounter_resource and correcting_pending_reaction(room, kwargs)):
                raise HTTPException(409, "Finish the pending decision before changing combat")
            starts_action = True
        if execute in (unarmed_action, end_flurry):
            starts_action = True
        if execute in (roll_sheet_resource_action, roll_sheet_ability_action,
                       roll_sheet_death_saving_throw, update_sheet_condition, update_sheet_exhaustion,
                       resolve_roll, roll_sheet_attack, roll_sheet_damage):
            affected = {sanitize_identifier(kwargs.get("targetSheetId") or ""), sanitize_identifier(kwargs.get("sheet_id") or "")}
            if execute is resolve_roll:
                protected = protected or bool(affected.intersection(room.active_concentrations))
                for r in room.pending_rolls.values():
                    if r.id == sanitize_identifier(kwargs.get("roll_id") or ""):
                        affected.add(r.sheetId)
                        protected = protected or bool(r.resolution == RollResolutionMode.APPLY_DAMAGE
                                                      or r.pendingEffect or r.containsAttack or r.areaStrike
                                                      or r.casterOnly or r.blockedByDefense)
            if execute is update_sheet_condition:
                from dnd_board.rules.timed_spells import duration
                status = enum_value(ConditionType, kwargs.get("condition"))
                from dnd_board.rules.shared.condition_effects import breaks_concentration
                if status in (ConditionType.PRONE, ConditionType.EXHAUSTION, ConditionType.DEAFENED, ConditionType.BLINDED) or breaks_concentration([status]) or duration(status):
                    protected = True
            protected = protected or held_gear.tracked(room) or bool(room.natural_sleep)
            starts_action = execute in (roll_sheet_death_saving_throw, update_sheet_exhaustion,
                                         roll_sheet_attack, roll_sheet_damage, roll_sheet_ability_action) or protected or bool(room.party and any(
                m.sheet and m.sheet.pactWeaponId and normalize_party_member_id(m.id, f"player-{i}") in affected
                for i, m in enumerate(room.party.members, 1)
            ))
        if not (approved or selection or room.selection or room.casting_notifications is not None or starts_action or starts_hit or resumes_check):
            return await endpoint(room_id, *args, **kwargs)
        # Preserve sockets and board state. A resumed callback still references this room
        # and the shared set of responders reserved by the entire interruption chain.
        # consume_circumstance compares frozen rulings by identity. Keep them
        # shared with suspended callbacks, even after a rejected response.
        before = deepcopy(
            {k: v for k, v in vars(room).items() if k not in {"players", "tokens", "fog", "pending_cast"}},
            memo={id(ruling): ruling for ruling in room.circumstances.values()},
        )
        pending = room.pending_cast
        reserved = set(pending.unavailable) if pending else set()
        room.casting_notifications = []
        denial = None
        retry = None
        try:
            try:
                if approved:
                    original = room.proposals.pop(approved[0].id)
                    room.last_review[original.owner] = f"Approved · {original.label}"
                if selection:
                    room.selection = selection
                result = await endpoint(room_id, *args, **kwargs)
                if room.selection:
                    await resolve_selection(room)
                elif approved:
                    await after_checkpoint(broadcast_sheet_state)(room)
            except HTTPException as error:
                from dnd_board.character_sheet import RollLogEntryType
                # Pre-declaration denials produce a blocked roll, which belongs in history.
                blocked = ((casting or execute in (roll_sheet_attack, roll_sheet_damage, change_weapon_bond, extinguish_self, take_dodge, take_patient_defense, take_step_wind, take_movement_action, travel, opportunity_attack, ready_action))
                           and room.roll_history
                           and room.roll_history[-1].entryType == RollLogEntryType.ROLL_BLOCKED
                           and room.roll_history[-1] not in before["roll_history"])
                # Keep deliberate cancellations so stale prompts cannot lock the room.
                canceled = isinstance(error.__cause__, StaleResolutionError) or (
                    starts_hit and prompt.id not in room.pending_resolution_prompts
                    and prompt.effectExecutionId not in room.pending_effect_executions
                )
                if approved or selection or (not blocked and not canceled):
                    raise
                if canceled:
                    room.selection = None
                denial = error
            held_before = {key for key, active in before["active_concentrations"].items() if active.held}
            if held_before:
                participants = {p.participantId for p in room.encounter.participants} if room.encounter else set()
                for key in held_before - participants:
                    active = room.active_concentrations.get(key)
                    if active and active.held:
                        del room.active_concentrations[key]
            if helping != assistance.active(room.encounter):
                await after_checkpoint(broadcast_room_state)(room)
            # Resolved roll messages carry conditions but omit derived passive scores.
            if (awareness_changed(before, room) or before["hiding"] != room.hiding
                    or before["equipment_slots"] != room.equipment_slots
                    or held_before - {key for key, active in room.active_concentrations.items() if active.held}
                    or hit_restrictions.active(before["encounter"]) != hit_restrictions.active(room.encounter)
                    or defenses.actors(before["encounter"]) - defenses.actors(room.encounter)
                    or before["footwear"] != room.footwear or before["stowed_footwear"] != room.stowed_footwear
                    or helping != assistance.active(room.encounter)
                    or dodge.actors(before["encounter"]) - dodge.actors(room.encounter)
                    or ready.actors(before["encounter"]) - ready.actors(room.encounter)
                    or movement.actors(before["encounter"]) - movement.actors(room.encounter)):
                await after_checkpoint(broadcast_sheet_state)(room)
            messages = room.casting_notifications
            if checkpoint_ready(room):
                room.casting_notifications = None
                if resumes_check or execute in (respond_to_inspiration, respond_to_save):
                    retry = decision_retry(room, endpoint, (args, kwargs), result, messages)
                save_room_to_disk(room)
            else:
                room.casting_notifications = []
        except Exception as error:
            vars(room).update(before)
            room.pending_cast = pending
            if pending:
                pending.unavailable.clear()
                pending.unavailable.update(reserved)
            if isinstance(error, OSError) or (execute is stabilize_character and isinstance(error, ValueError)):
                if retry:
                    room.retry_decision = retry
                    raise HTTPException(503, "Could not save. Retry the same decision") from error
                raise HTTPException(503, "Could not save the action") from error
            raise
        for send in messages:
            await send()
        if denial:
            raise denial
        return result
    return execute


def after_checkpoint(send):
    async def notify(room, *args):
        if room.casting_notifications is None:
            return await send(room, *args)
        room.casting_notifications.append(partial(send, room, *args))
    return notify


def resolution_operations() -> ResolutionOperations:
    return ResolutionOperations(
        source_sheet=source_sheet_for_roll,
        all_sheets=all_room_sheets,
        state_persistence=character_state_persistence(),
        action_operations=action_operations(),
        save=save_room_to_disk,
        broadcast=after_checkpoint(broadcast),
        broadcast_room=after_checkpoint(broadcast_room_state),
        history_limit=ROLL_HISTORY_LIMIT,
    )


def character_state_persistence() -> CharacterStatePersistence:
    return CharacterStatePersistence(
        save_room=save_room_to_disk,
        load_conditions=sheet_conditions,
        persist_conditions=persist_sheet_conditions,
        rebuild_sheet=lambda room, token_id: token_to_sheet(
            room.tokens[token_id], room.id, room.hit_points.get(token_id)
        ) if token_id in room.tokens else None,
    )


def action_operations() -> ActionOperations:
    return ActionOperations(
        inventory=member_inventory,
        broadcast_sheets=after_checkpoint(broadcast_sheet_state),
        all_sheets=all_room_sheets,
        state_persistence=character_state_persistence(),
        save=save_room_to_disk,
        broadcast=after_checkpoint(broadcast),
        broadcast_room=after_checkpoint(broadcast_room_state),
        history_limit=ROLL_HISTORY_LIMIT,
    )


def progression_operations() -> ProgressionOperations:
    return ProgressionOperations(
        update_member=update_party_member_config,
        state_persistence=character_state_persistence(),
    )


def campaign_paths() -> CampaignPaths:
    return CampaignPaths(
        campaign_dir=CAMPAIGN_DIR,
        legacy_save_dir=LEGACY_SAVE_DIR,
        save_dir=SAVE_DIR,
        default_campaign_id=DEFAULT_CAMPAIGN_ID,
        max_players=MAX_PLAYERS,
    )


def board_operations() -> BoardOperations:
    return BoardOperations(
        broadcast=broadcast,
        broadcast_room=broadcast_room_state,
        send=send,
        get_board=get_board,
        get_asset=get_asset,
        get_room_board=get_room_board,
        board_to_dict=board_to_dict,
        remove_pending_rolls=remove_pending_rolls_for_token,
        state_persistence=character_state_persistence(),
        default_token_color=DEFAULT_TOKEN_COLOR,
        minimum_token_radius=MIN_TOKEN_RADIUS,
        maximum_token_radius=MAX_TOKEN_RADIUS,
        default_token_radius=DEFAULT_TOKEN_RADIUS,
        minimum_reveal_distance=MIN_REVEAL_POINT_DISTANCE,
        reveal_distance_ratio=REVEAL_POINT_DISTANCE_RATIO,
    )


def elapse_items(room, seconds):
    lights_changed = lighting.tick(room, seconds)
    return scrap.tick(room, seconds, normalize_party_member_id) or lights_changed


def encounter_operations() -> EncounterOperations:
    from dnd_board.application.resource_service import recover_sheet_resources

    return EncounterOperations(
        elapse_round=lambda room: elapse_time(room, rest_timing.ROUND_SECONDS),
        refresh=lambda room, sheet: token_to_sheet(room.tokens[sheet.tokenId], room.id, room.hit_points.get(sheet.tokenId)),
        broadcast_sheets=after_checkpoint(broadcast_sheet_state),
        save=save_room_to_disk,
        broadcast_room=after_checkpoint(broadcast_room_state),
        resolve_turn_boundary=lambda room, sheet, event_type: resolve_turn_boundary_event(
            room,
            sheet,
            event_type,
            resolution_operations(),
        ),
        recover_resources=recover_sheet_resources,
        ground=lambda room, sheet: ground_oil.hit(room, sheet, action_operations()),
        ice_save=lambda room, sheet: ice.start(room, sheet, action_operations()),
        burn=lambda room, sheet: burning.damage(room, sheet, action_operations()),
        escape_save=lambda room, player, sheet, key: escape_saves.resolve(room, player, sheet, key, action_operations()),
        finish_breath=lambda room, sheet: breathing.finish_turn(room, sheet, character_state_persistence()),
    )


async def action_service_response(operation: Any) -> dict[str, Any]:
    try:
        return await operation
    except ActionServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error


@app.get("/health")
async def health() -> PlainTextResponse:
    return PlainTextResponse("ok")


@app.post("/api/rooms/{room_id}/tokens/{token_id}/avatar")
async def upload_avatar(room_id: str, token_id: str, playerKey: str, file: UploadFile = File(...)) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    token = room.tokens.get(token_id)
    if token is None:
        raise HTTPException(status_code=404, detail="Token not found")

    player = Player(id="http-upload", name="Uploader", player_key=normalize_player_key(playerKey, room.id), websocket=None)
    if not can_control_token(player, token):
        raise HTTPException(status_code=403, detail="Cannot update another player's avatar")

    content = await file.read()
    if len(content) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=400, detail="Avatar image is too large")

    avatar_png = convert_avatar_to_png(content)

    target_dir = UPLOAD_DIR / room.id / token.id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "avatar.png"
    target.write_bytes(avatar_png)

    token.avatarUrl = f"/uploads/{room.id}/{token.id}/avatar.png?v={time_ns()}"
    save_room_to_disk(room)
    await broadcast(room, {"type": "token_updated", "token": token_to_dict(token)})
    return {"token": token_to_dict(token)}


@app.post("/api/rooms/{room_id}/tokens/{token_id}/radius")
async def resize_token(room_id: str, token_id: str, playerKey: str, radius: float) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player(id="http-resize", name="DM", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    token = await set_token_radius(room, player, token_id, radius)
    if token is None:
        raise HTTPException(status_code=404 if is_dm(player) else 403, detail="Token resize failed")
    return {"token": token_to_dict(token)}


@app.post("/api/rooms/{room_id}/save")
async def save_room(room_id: str, playerKey: str) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    if normalize_player_key(playerKey, sanitized_room_id) != "dm":
        raise HTTPException(status_code=403, detail="Only the DM can save room state")

    room = get_or_create_room(sanitized_room_id)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    save_room_to_disk(room)
    return {
        "roomId": room.id,
        "saved": True,
        "tokens": [token_to_dict(token) for token in room.tokens.values()],
        "fog": fog_to_dict(room.fog),
        "board": board_to_dict(get_room_board(room)),
    }


@app.get("/api/rooms/{room_id}/state")
async def get_room_state(room_id: str) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    return room_state_message(room)


class GroupedInitiativeRequest(BaseModel, extra="forbid"):
    participants: list[str]
    groups: dict[str, StrictInt]


@app.post("/api/rooms/{room_id}/encounter/initiative")
@gameplay_checkpoint
async def roll_encounter_initiative(
    room_id: str,
    playerKey: str,
    participantIds: list[str] | GroupedInitiativeRequest | initiative.TableRolls = Body(),
    fixed: bool = False,
    surprised: list[str] | None = Query(default=None),
    skipProficiency: list[str] | None = Query(default=None),
    recover: list[str] | None = Query(default=None),
    turnId: str | None = None,
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-encounter-initiative", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if not is_dm(player):
        raise HTTPException(status_code=403, detail="Only the DM can manage encounters")
    sheets = visible_sheets(room, player)
    by_id = {sheet.id: sheet for sheet in sheets}

    from dnd_board.application import initiative_recovery

    outcomes = {}
    selected = []
    if recover:
        if fixed:
            raise HTTPException(400, "Fixed scores do not trigger recovery")
        if isinstance(participantIds, initiative.TableRolls):
            rollers = participantIds.rolled
        else:
            if turnId != (room.encounter.turnId if room.encounter else None):
                raise HTTPException(409, "Turn changed. Reopen encounter setup.")
            rollers = participantIds.participants if isinstance(participantIds, GroupedInitiativeRequest) else participantIds
        try:
            selected = initiative_recovery.select(by_id, rollers, recover)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    async def finalize(results, rolled, delayed=False):
        async def finish(healing, publish):
            return await commit_results(results, rolled, healing, publish)

        return await initiative_recovery.resolve(room, selected, finish, delayed)

    async def commit_results(results, rolled, healing, delayed):
        from dnd_board.application.knockout import interrupt

        initiative.finish_roll(room, by_id, results, rolled)
        changed = False
        for entry in results:
            key = entry["participantId"]
            if key not in rolled:
                continue
            sheet = by_id[key]
            updates = initiative_recovery.recover(room, sheet, selected, healing, character_state_persistence())
            if key in room.knockouts:
                interrupt(room, key)
                changed = True
            if updates:
                changed = True
                entry["recovered"] = updates
            if updates or entry.get("tableRoll") or key in outcomes:
                source = "Table Initiative" if entry.get("tableRoll") else "Initiative"
                summary = outcomes.get(key, f"{sheet.name} · {source} · {entry['total']}")
                if updates:
                    summary += " · Recovered " + ", ".join(entry["recovered"])
                record_event(room, player, key, "initiative", summary)
        if changed:
            await after_checkpoint(broadcast_sheet_state)(room)
        if changed or outcomes or isinstance(participantIds, initiative.TableRolls):
            save_room_to_disk(room)
        if delayed:
            async def publish_initiative(room):
                for viewer in list(room.players.values()):
                    if is_dm(viewer):
                        await send(viewer, {"type": "initiative_result", "initiatives": results})
            await after_checkpoint(publish_initiative)(room)
        return {"roomId": room.id, "initiatives": results}

    if isinstance(participantIds, initiative.TableRolls):
        if fixed or surprised or skipProficiency:
            raise HTTPException(400, "Enter final table totals with all modifiers already applied")
        try:
            results = participantIds.results(room, by_id)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return await finalize(results, set(participantIds.rolled))

    try:
        groups = {}
        if isinstance(participantIds, GroupedInitiativeRequest):
            groups = participantIds.groups
            participantIds = participantIds.participants
        surprised_ids = frozenset(surprised or [])
        if skipProficiency:
            eligible = {s.id for s in sheets if s.initiativeProficiency and s.id in participantIds}
            if fixed or not set(skipProficiency) <= eligible:
                raise HTTPException(400, "Only selected combatants with Initiative proficiency can decline it on rolls")
            sheets = [replace(s, initiativeBonus=s.initiativeBonus - s.initiativeProficiency)
                      if s.id in skipProficiency else s for s in sheets]
        if fixed:
            scores = initiative_scores(participantIds, sheets, surprised=surprised_ids, groups=groups)
            room.initiative_draft = None
            return {"initiatives": scores}
        rolls = {}
        results = roll_initiatives(participantIds, sheets, rolls=rolls, surprised=surprised_ids, groups=groups)
    except EncounterServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    for sheet_id, roll in rolls.items():
        consume_circumstance(room, by_id[sheet_id], roll)
    remaining = iter(results)

    def commit(entry, sheet, chosen):
        kept = chosen.total - chosen.modifier
        entry.update(die=kept, modifier=chosen.modifier, total=chosen.total)
        advantages = initiative.advantage_features(sheet)
        if advantages:
            entry["advantageFeatures"] = advantages
        if sheet.id in surprised_ids or chosen.circumstance or chosen.dieReplacements or advantages:
            summary = f"{sheet.name} · Initiative"
            for feature in advantages:
                summary += f" · {feature} grants Advantage"
            if sheet.id in surprised_ids:
                summary += " · Surprise imposes Disadvantage"
                if chosen.d20Advantage:
                    summary += " (canceled by Advantage)"
            if chosen.circumstance:
                summary += f" · DM grants {enum_label(chosen.circumstance.mode)}"
            for change in chosen.dieReplacements or []:
                summary += f" · Inspiration {change.original} → {change.replacement}"
            outcomes[sheet.id] = f"{summary} · {chosen.total}"

    async def advance(delayed=False):
        for entry in remaining:
            sheet = by_id[entry["participantId"]]
            roll = rolls[sheet.id]
            if not available(room, sheet):
                commit(entry, sheet, roll)
                continue

            async def resume(chosen):
                commit(entry, sheet, chosen)
                return await advance(True)

            return await offer_inspiration(room, sheet, roll, resume)
        return await finalize(results, set(rolls), delayed)

    return await advance()


@app.post("/api/rooms/{room_id}/encounter")
@gameplay_checkpoint
async def start_room_encounter(
    room_id: str,
    playerKey: str,
    participants: list[EncounterParticipant] | initiative.ExchangedOrder = Body(),
    openingOrder: list[str] | None = Query(default=None),
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-encounter-start", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if room.rest_progress.stage:
        raise HTTPException(409, "Finish or cancel travel before starting an encounter")
    if room.pending_rest is not None:
        raise HTTPException(status_code=409, detail="Finish the pending rest choices before starting an encounter")
    sheets = visible_sheets(room, player)
    if isinstance(participants, initiative.ExchangedOrder):
        if not is_dm(player):
            raise HTTPException(403, "Only the DM can confirm Initiative")
        try:
            initiative.validate_order(room, participants, {sheet.id: sheet for sheet in sheets})
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        for swap in participants.swaps:
            record_event(room, player, swap.holder, "initiative", "Initiative swapped with a willing ally")
        participants = participants.participants
    try:
        encounter = await begin_encounter(
            room,
            player,
            participants,
            sheets,
            encounter_operations(),
            opening_order=openingOrder,
        )
    except EncounterServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    room.initiative_draft = None
    record_event(room, player, "", "encounter", "Encounter started")
    save_room_to_disk(room)
    return {"roomId": room.id, "encounter": encounter_to_dict(encounter)}


def check_edited_turn(room: Room, turn_id: str | None) -> None:
    if turn_id is not None and (not room.encounter or room.encounter.turnId != turn_id):
        raise HTTPException(409, "Turn changed. Reopen encounter setup.")


@app.put("/api/rooms/{room_id}/encounter")
@gameplay_checkpoint
async def edit_room_encounter(
    room_id: str,
    playerKey: str,
    participants: list[EncounterParticipant] = Body(),
    turnId: str | None = None,
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-encounter-edit", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    check_edited_turn(room, turnId)
    try:
        encounter = await update_encounter_order(
            room,
            player,
            participants,
            visible_sheets(room, player),
            encounter_operations(),
        )
    except EncounterServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    record_event(room, player, "", "encounter", "Initiative order updated")
    save_room_to_disk(room)
    return {"roomId": room.id, "encounter": encounter_to_dict(encounter)}


@app.post("/api/rooms/{room_id}/encounter/advance")
@gameplay_checkpoint
async def advance_room_encounter(room_id: str, playerKey: str, turnId: str,
                                 moverSize: str = "", occupantSize: str = "", escapeRoute: EscapeRoute | None = None,
                                 escapeCast: str | None = None, escapeSight: bool | None = None) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-encounter-advance", "Encounter", normalize_player_key(playerKey, room.id), None, room.id)
    if moverSize or occupantSize:
        if not is_dm(player):
            raise HTTPException(403, "Only the DM confirms shared space")
        if not room.encounter or room.encounter.turnId != turnId or not checkpoint_ready(room):
            raise HTTPException(409, "Check the current turn and pending decisions")
        current = get_visible_sheet(room, player, room.encounter.currentParticipantId)
        if current is None:
            raise HTTPException(409, "Current participant unavailable")
        try:
            movement.Space(moverSize, occupantSize).end_turn(room, player, current, character_state_persistence())
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        await after_checkpoint(broadcast_sheet_state)(room)
    if not is_dm(player) and room.encounter:
        active = escape_saves.applicable(room, room.encounter.currentParticipantId)
        if active and escapeRoute and not public_subject(room, active.casterSheetId):
            raise HTTPException(403, "Ask the DM to confirm line of sight")
    try:
        encounter = await advance_encounter_turn(
            room,
            player,
            turnId,
            visible_sheets(room, Player("encounter-dm", "DM", "dm", None, room.id)),
            encounter_operations(), escape_route=escapeRoute, escape_cast=escapeCast, escape_sight=escapeSight,
        )
    except EncounterServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    record_event(room, player, "", "encounter", "Turn advanced")
    save_room_to_disk(room)
    return {"roomId": room.id, "encounter": encounter_to_dict(encounter)}


@app.delete("/api/rooms/{room_id}/encounter")
@gameplay_checkpoint
async def end_room_encounter(room_id: str, playerKey: str, encounterId: str | None = None) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-encounter-end", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if encounterId is not None and (not room.encounter or room.encounter.encounterId != encounterId):
        raise HTTPException(409, "Encounter changed. Check the current encounter.")
    try:
        await stop_encounter(room, player, encounter_operations())
    except EncounterServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    record_event(room, player, "", "encounter", "Encounter ended")
    save_room_to_disk(room)
    return {"roomId": room.id, "encounter": None}


@app.post("/api/rooms/{room_id}/encounter/participants/{participant_id}/resources/{resource_id}")
@gameplay_checkpoint
async def adjust_room_encounter_resource(
    room_id: str,
    participant_id: str,
    resource_id: str,
    playerKey: str,
    current: int,
    turnId: str | None = None,
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    check_edited_turn(room, turnId)
    player = Player("http-encounter-resource", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(participant_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    resource = enum_value(ResourceId, resource_id)
    if resource is None:
        raise HTTPException(status_code=422, detail="Unknown encounter resource")
    try:
        encounter = await adjust_encounter_resource(
            room,
            player,
            sheet.id,
            resource,
            current,
            encounter_operations(),
        )
    except EncounterServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error
    participant = next(
        entry for entry in encounter.participantStates
        if entry.participantId == sheet.id
    )
    adjusted = next(
        entry.current for entry in participant.resources
        if entry.resource == resource
    )
    await log_action_note(
        room,
        sheet,
        player,
        "Encounter",
        f"{resource.value} adjusted to {adjusted}",
        DiceType.D20,
        [],
        action_operations(),
    )
    return {"roomId": room.id, "encounter": encounter_to_dict(encounter)}


@app.get("/api/rooms/{room_id}/sheet")
async def get_room_sheets(room_id: str, playerKey: str) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet", name="Sheet Viewer", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    return sheet_state_message(room, player)


@app.get("/api/rooms/{room_id}/sheet/{sheet_id}")
async def get_room_sheet(room_id: str, sheet_id: str, playerKey: str) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet", name="Sheet Viewer", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    return {"roomId": room.id, "playerKey": player.player_key, "sheet": project_sheet(sheet)}


@app.get("/api/rooms/{room_id}/character-builder/options")
async def get_character_builder_options(room_id: str) -> dict[str, Any]:
    return {"roomId": sanitize_room_id(room_id), **character_builder_options()}


@app.post("/api/rooms/{room_id}/characters")
async def create_room_character(room_id: str, playerKey: str, payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-character-builder", name="Character Builder", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    body = payload if isinstance(payload, dict) else {}
    requested_member_id = sanitize_identifier(str(body.get(payload_key(CharacterBuilderPayloadField.MEMBER_ID), "")))
    member_id = requested_member_id or ("player-1" if is_dm(player) else player.player_key)
    if normalize_party_member_id(member_id, "") != member_id:
        raise HTTPException(status_code=400, detail="Choose a player slot")
    if not is_dm(player) and member_id != player.player_key:
        raise HTTPException(status_code=403, detail="Cannot create a character for another player")
    existing_member = party_member_by_id(member_id, room.id)
    if existing_member is not None:
        raise HTTPException(status_code=400, detail="That player slot is already in the game")
    if len(load_party_members(room.id)) >= MAX_PLAYERS:
        raise HTTPException(status_code=400, detail="The party already has 8 characters")

    try:
        builder_request = character_builder_request_from_payload(body, default_member_id=member_id, default_owner=member_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    member = build_party_member_config(builder_request)
    save_party_member_config(room.id, member)
    refresh_party_token(room, member)
    room.resource_uses.pop(member.id, None)
    room.long_rest_capacity.pop(member.id, None)
    room.circumstances.pop(member.id, None)
    room.hit_points.pop(member.id, None)
    room.temporary_hit_points.pop(member.id, None)
    room.max_hit_point_increases.pop(member.id, None)
    room.max_hit_point_reductions.pop(member.id, None)
    room.exhaustion_levels.pop(member.id, None)
    room.natural_sleep.pop(member.id, None)
    room.condition_overrides.pop(member.id, None)
    room.condition_removals.pop(member.id, None)
    room.condition_durations.pop(member.id, None)
    ground_oil.forget(room, member.id)
    thin_ice.forget(room, member.id)
    room.coatings.pop(member.id, None)
    room.burning.pop(member.id, None)
    room.intake.pop(member.id, None)
    room.loads.pop(member.id, None)
    room.impacts.pop(member.id, None)
    room.descents.pop(member.id, None)
    room.timed_conditions.pop(member.id, None)
    room.weather.pop(member.id, None)
    room.ice.pop(member.id, None)
    room.temperatures.pop(member.id, None)
    room.exposures.pop(member.id, None)
    room.breathing.pop(member.id, None)
    room.footwear.pop(member.id, None)
    room.stowed_footwear.pop(member.id, None)
    room.hiding.pop(member.id, None)
    room.failed_appeals = [a for a in room.failed_appeals if member.id not in (a.actor, a.target)]
    room.voice_blocked.pop(member.id, None)
    room.underwater.pop(member.id, None)
    room.damage_resistances.pop(member.id, None)
    room.damage_vulnerabilities.pop(member.id, None)
    room.damage_immunities.pop(member.id, None)
    record_event(room, player, member.id, "creation", f"Created {member.name}")
    save_room_to_disk(room)
    await broadcast_room_state(room)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/rolls/attack")
@gameplay_checkpoint
async def roll_sheet_attack(room_id: str, sheet_id: str, playerKey: str, attackId: str = "main-hand", weaponOption: str | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "", distanceFeet: int | None = None, bonus: bool = False, flurryStrike: str | None = None, reviewSight: bool = False) -> dict[str, Any]:
    return await create_attack_roll(room_id, sheet_id, playerKey, attackId, weaponOption, turnId, bonus, flurryStrike)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/rolls/damage")
@gameplay_checkpoint
async def roll_sheet_damage(room_id: str, sheet_id: str, playerKey: str, attackId: str = "main-hand", weaponOption: str | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "") -> dict[str, Any]:
    return await create_damage_roll(room_id, sheet_id, playerKey, attackId, weaponOption, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/conjured/{action}")
@gameplay_checkpoint
async def change_conjured_weapon(room_id: str, sheet_id: str, playerKey: str, action: conjured_weapons.Action,
                                 castKey: str | None = None, spellSlotLevel: int | None = None,
                                 confirmed: bool = False, startedAt: int | None = None, revision: int | None = None,
                                 turnId: str | None = None, targets: str | None = None, intent: str = "", reviewSight: bool = False):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(conjured_weapons.change(
        room, player, sheet, action, castKey, spellSlotLevel, confirmed, startedAt, revision, turnId, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/hand")
@gameplay_checkpoint
async def adjust_hand(room_id: str, sheet_id: str, playerKey: str, startedAt: int, revision: int,
                      hp: int | None = None, cover: bool | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can adjudicate the object")
    active = room.active_concentrations.get(sheet.id)
    state = active.repeatedAttack if active else None
    if (not checkpoint_ready(room) or not state or not state.hand or
            (startedAt, revision) != (state.startedAt, state.revision) or (hp is None) == (cover is None)):
        raise HTTPException(409, "Check the current hand")
    if hp is not None:
        if not 0 <= hp <= state.hand.maximum:
            raise HTTPException(400, "Check hand HP")
        if hp == state.hand.current:
            return {"roomId": room.id, "unchanged": True}
        if hp:
            arcane_hand.change(active, current=hp)
        else:
            del room.active_concentrations[sheet.id]
        message = f"Hand HP {hp}/{state.hand.maximum}" if hp else "Hand destroyed"
    else:
        if not state.hand.interposing:
            raise HTTPException(409, "The hand is not interposing")
        if cover == state.hand.cover:
            return {"roomId": room.id, "unchanged": True}
        arcane_hand.change(active, cover=cover)
        message = "Half Cover applies" if cover else "Half Cover no longer applies"
    return await arcane_hand.result(room, player, sheet, message, action_operations())


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/fey-sight")
@gameplay_checkpoint
async def set_fey_sight(room_id: str, sheet_id: str, playerKey: str, targetSheetId: str,
                        startedAt: int, revision: int, visible: bool, expire: bool = False):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can adjudicate sight")
    active = room.active_concentrations.get(sheet.id)
    state = active.repeatedAttack if active else None
    if (not checkpoint_ready(room) or not state or (state.startedAt, state.revision) != (startedAt, revision)
            or targetSheetId not in state.feyFear):
        raise HTTPException(409, "Check the current fear effect")
    victim = get_visible_sheet(room, player, targetSheetId)
    if not victim:
        raise HTTPException(404, "Target sheet not found")
    victims = dict(state.feyFear)
    if expire:
        if room.encounter and any(p.participantId == sheet.id for p in room.encounter.participants):
            raise HTTPException(409, "Fear expires on the caster’s next turn")
        del victims[targetSheetId]
        ruling = "fear expired outside initiative"
    else:
        victims[targetSheetId] = visible
        ruling = "at least one source in sight" if visible else "both sources out of sight"
    active.repeatedAttack = replace(state, feyFear=victims, revision=state.revision + 1)
    subject = sheet.id if public_subject(room, targetSheetId) else targetSheetId
    record_event(room, player, subject, "spell", f"{sheet.name} · Conjure Fey · {victim.name} · {ruling}")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"visible": victims.get(targetSheetId)}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/repeat/{action}")
@gameplay_checkpoint
async def change_repeated_attack(room_id: str, sheet_id: str, playerKey: str, action: repeated_attacks.Action,
                                 castKey: str | None = None, spellSlotLevel: int | None = None,
                                 confirmed: bool = False, startedAt: int | None = None, revision: int | None = None,
                                 turnId: str | None = None, targets: str | None = None, intent: str = "",
                                 hand: arcane_hand.Mode | None = None, reviewSight: bool = False):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(repeated_attacks.change(
        room, player, sheet, action, castKey, spellSlotLevel, confirmed, startedAt, revision, turnId, action_operations(), hand,
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/area/{action}")
@gameplay_checkpoint
async def change_area(room_id: str, sheet_id: str, playerKey: str, action: sustained_areas.AreaAction,
                      castKey: str | None = None, spellSlotLevel: int | None = None, storm: bool | None = None,
                      confirmed: bool = False, startedAt: int | None = None, strikes: int | None = None,
                      turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(sustained_areas.change(
        room, player, sheet, action, castKey, spellSlotLevel, storm, confirmed, startedAt, strikes, turnId, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/volley")
@gameplay_checkpoint
async def cast_volley(room_id: str, sheet_id: str, playerKey: str, request: volley.Cast, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(volley.cast(
        room, player, sheet, request, turnId, visible_sheets(room, player), action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/hold")
@gameplay_checkpoint
async def hold_spell(room_id: str, sheet_id: str, playerKey: str, turnId: str, request: held.Declare):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(held.declare(room, player, sheet, request, turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/release")
@gameplay_checkpoint
async def release_spell(room_id: str, sheet_id: str, playerKey: str, turnId: str, request: held.Release):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(held.release(
        room, player, sheet, request, turnId, visible_sheets(room, player), action_operations(), resolution_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/protection/cast")
@gameplay_checkpoint
async def cast_protection(room_id: str, sheet_id: str, playerKey: str, castKey: str,
                          targets: list[str] = Body(), confirmed: bool = False, invalidCount: int = 0,
                          turnId: str | None = None, spellSlotLevel: int | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    recipients = []
    for target in targets:
        recipient = get_visible_sheet(room, player, target)
        if not recipient:
            raise HTTPException(404, "Choose a visible creature")
        recipients.append(recipient)
    return await action_service_response(protections.cast(
        room, player, sheet, recipients, invalidCount, confirmed, castKey, spellSlotLevel, turnId, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/movement-spell/end")
@gameplay_checkpoint
async def end_movement_spell(room_id: str, sheet_id: str, playerKey: str, startedAt: int):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    active = room.active_concentrations.get(sheet.id)
    if not checkpoint_ready(room) or not active or not active.movementSpell or active.movementSpell.startedAt != startedAt:
        raise HTTPException(409, "Check the current concentration and pending decisions")
    clear_active_concentration(room, sheet.id, character_state_persistence())
    record_event(room, player, sheet.id, "spell", f"{sheet.name} · Ended {active.spellName}")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/protection/end")
@gameplay_checkpoint
async def end_protection(room_id: str, sheet_id: str, playerKey: str, startedAt: int):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    active = room.active_concentrations.get(sheet.id)
    if not checkpoint_ready(room) or not active or not active.protection or active.protection.startedAt != startedAt:
        raise HTTPException(409, "Check the current concentration and pending decisions")
    del room.active_concentrations[sheet.id]
    record_event(room, player, sheet.id, "spell", f"{sheet.name} · Ended {active.spellName}")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/protection/choose")
@gameplay_checkpoint
async def choose_protection(room_id: str, sheet_id: str, playerKey: str, turnId: str, replace: bool):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    choice = room.protection_choice
    if not room.encounter or room.encounter.turnId != turnId or not choice or choice[0] != sheet.id:
        raise HTTPException(409, "No matching temporary HP choice")
    if replace:
        room.temporary_hit_points[sheet.tokenId] = choice[1]
    room.protection_choice = None
    await resume_turn_transition(room, all_room_sheets(room), encounter_operations())
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/weapon-bond/{action}")
@gameplay_checkpoint
async def change_weapon_bond(room_id: str, sheet_id: str, action: weapon_bonds.BondAction, playerKey: str,
                             key: str, holder: str | None = None, confirmed: bool = False,
                             turnId: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    members = {normalize_party_member_id(m.id, f"player-{i}"): m
               for i, m in enumerate(room.party.members if room.party else [], 1)}
    if action == weapon_bonds.BondAction.TOUCH and (not holder or not get_visible_sheet(room, player, holder)):
        raise HTTPException(404, "Choose a visible weapon holder")
    return await action_service_response(weapon_bonds.change(
        room, player, sheet, members, action, key, holder, confirmed, turnId, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/exchange/{key}")
@gameplay_checkpoint
async def exchange_resource(room_id: str, sheet_id: str, key: str, playerKey: str,
                            turnId: str | None = None) -> dict[str, Any]:
    from dnd_board.application.exchanges import exchange
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(exchange(room, player, sheet, key, turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/casting/{key}")
@gameplay_checkpoint
async def cast_table_spell(room_id: str, sheet_id: str, key: str, playerKey: str,
                           turnId: str | None = None, spellSlotLevel: int | None = None) -> dict[str, Any]:
    from dnd_board.application.table_spells import cast
    room, player, caster = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(cast(room, player, caster, key, turnId, spellSlotLevel, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/mark/{action}")
@gameplay_checkpoint
async def update_mark(
    room_id: str, sheet_id: str, action: MarkAction, playerKey: str,
    targetSheetId: str | None = None, castKey: str | None = None,
    spellSlotLevel: int | None = None, turnId: str | None = None,
) -> dict[str, Any]:
    room, player, caster = roll_context(room_id, sheet_id, playerKey)
    target = get_visible_sheet(room, player, sanitize_identifier(targetSheetId)) if targetSheetId else None
    return await action_service_response(change_mark(
        room, player, caster, target, action, castKey, spellSlotLevel, turnId, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/spells/{spell_id}/rolls/attack")
@gameplay_checkpoint
async def roll_sheet_spell_attack(room_id: str, sheet_id: str, spell_id: str, playerKey: str, spellSlotLevel: int | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "", reviewSight: bool = False) -> dict[str, Any]:
    return await create_spell_attack_roll(room_id, sheet_id, playerKey, spell_id, spellSlotLevel, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/spells/{spell_id}/rolls/weapon-attack")
@gameplay_checkpoint
async def roll_sheet_bound_weapon_attack(room_id: str, sheet_id: str, spell_id: str, playerKey: str, equipmentInstanceId: str, effectIndex: int = 0, choiceIndex: int | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "", distanceFeet: int | None = None, reviewSight: bool = False) -> dict[str, Any]:
    return await create_bound_weapon_spell_roll(room_id, sheet_id, playerKey, spell_id, effectIndex, equipmentInstanceId, choiceIndex, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/spells/{spell_id}/rolls/damage")
@gameplay_checkpoint
async def roll_sheet_spell_damage(room_id: str, sheet_id: str, spell_id: str, playerKey: str, effectIndex: int = 0, spellSlotLevel: int | None = None, instanceIndex: int | None = None, damageSaveSucceeded: bool | None = None, choiceIndex: int | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "", reviewSight: bool = False) -> dict[str, Any]:
    return await create_spell_damage_roll(room_id, sheet_id, playerKey, spell_id, effectIndex, spellSlotLevel, instanceIndex, damageSaveSucceeded, choiceIndex, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/spells/{spell_id}/rolls/healing")
@gameplay_checkpoint
async def roll_sheet_spell_healing(room_id: str, sheet_id: str, spell_id: str, playerKey: str, effectIndex: int = 0, spellSlotLevel: int | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "") -> dict[str, Any]:
    return await create_spell_healing_roll(room_id, sheet_id, playerKey, spell_id, effectIndex, spellSlotLevel, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/spells/{spell_id}/rolls/temporary-hit-points")
@gameplay_checkpoint
async def roll_sheet_spell_temporary_hit_points(room_id: str, sheet_id: str, spell_id: str, playerKey: str, effectIndex: int = 0, spellSlotLevel: int | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "") -> dict[str, Any]:
    return await create_spell_temporary_hit_points_roll(room_id, sheet_id, playerKey, spell_id, effectIndex, spellSlotLevel, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/spells/{spell_id}/rolls/effect")
@gameplay_checkpoint
async def roll_sheet_spell_effect(room_id: str, sheet_id: str, spell_id: str, playerKey: str, effectIndex: int = 0, spellSlotLevel: int | None = None, choiceIndex: int | None = None, equipmentInstanceId: str | None = None, turnId: str | None = None, targets: str | None = None, intent: str = "", triggerId: str | None = None, confirmed: bool = False,
                                  dashMode: movement.SpeedMode | None = None, componentsConfirmed: bool = False, reviewSight: bool = False) -> dict[str, Any]:
    return await create_spell_condition_roll(room_id, sheet_id, playerKey, spell_id, effectIndex, spellSlotLevel,
                                             choiceIndex, equipmentInstanceId, turnId, dashMode, componentsConfirmed)


def check_senses(*, requiresHearing=False, requiresSight=False, lightlyObscured=False, heavilyObscured=False,
                 blindsightFeet=None, sightDistance=None, totalCover=None, **_):
    sight = requiresSight or lightlyObscured
    if heavilyObscured and (not sight or lightlyObscured):
        raise HTTPException(400, "Select sight and one level of obscuration")
    if any(value is not None for value in (blindsightFeet, sightDistance, totalCover)):
        if (not sight or not blindsightFeet or blindsightFeet < 0 or sightDistance is None
                or sightDistance < 0 or totalCover is None):
            raise HTTPException(400, "Confirm sight, positive Blindsight range, distance and Total Cover")
    return CheckSenses(requiresHearing, sight, lightlyObscured, heavilyObscured, blindsightFeet, sightDistance, totalCover)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/rolls/ability-check")
@gameplay_checkpoint
async def roll_sheet_ability_check(
    room_id: str, sheet_id: str, playerKey: str, ability: str,
    difficultyClass: int | None = None, skill: list[str] | None = Query(None),
    tool: list[str] | None = Query(None), task: list[int] | None = Query(None), turnId: str | None = None, intent: str = "",
    detail: str | None = None, qualified: bool = False, mapItem: str | None = None, wayfinding: bool = False,
    crowbar: str | None = None, leverage: bool = False, lightlyObscured: bool = False, requiresHearing: bool = False,
    requiresSight: bool = False, heavilyObscured: bool = False, blindsightFeet: int | None = None,
    sightDistance: int | None = None, totalCover: bool | None = None,
    wearer: str | None = None, item: str | None = None, subject: str | None = None, patch: str | None = None, revision: str | None = None,
    confirmed: bool = False, bonus: bool = False, travelTask: Literal["Forage", "Navigate", "Search"] | None = None,
) -> dict[str, Any]:
    room, player, actor = roll_context(room_id, sheet_id, playerKey)
    senses = check_senses(requiresHearing=requiresHearing, requiresSight=requiresSight, lightlyObscured=lightlyObscured,
                          heavilyObscured=heavilyObscured, blindsightFeet=blindsightFeet, sightDistance=sightDistance,
                          totalCover=totalCover)
    check_bonus = equipment_bonus(actor, ability, skill, mapItem, wayfinding, crowbar, leverage)
    if task is not None:
        if not checkpoint_ready(room):
            raise HTTPException(409, "Finish the pending decision first")
        try:
            use = utilize.plan(room, actor, senses=senses, task=task, tool=tool, skill=skill, ability=ability, difficultyClass=difficultyClass,
                               detail=detail, qualified=qualified, wearer=wearer, item=item, subject=subject,
                               patch=patch, revision=revision, confirmed=confirmed, bonus=bonus, turnId=turnId)
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        return await action_service_response(utilize.perform(
            room, player, actor, use, turnId, action_operations(), check_bonus, senses=senses))
    return await action_service_response(create_ability_score_action(
        room, player, actor, ability, action_operations(), skill_key=skill[0] if skill else None,
        tool_key=tool[0] if tool else None, turn_id=turnId, difficulty_class=difficultyClass, check_bonus=check_bonus,
        senses=senses,
        travel_label=f"{room.rest_progress.stage.terrain} · {travelTask}" if travelTask else None,
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/circumstance")
async def set_circumstance(
    room_id: str, sheet_id: str, playerKey: str, mode: str, test: str | None = None,
) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can rule on circumstances")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the current decision first")
    if mode == "clear":
        room.circumstances.pop(sheet.id, None)
    else:
        kind = enum_value(D20TestType, test)
        direction = enum_value(CircumstanceMode, mode)
        if kind is None or direction is None:
            raise HTTPException(400, "Choose a D20 test and Advantage or Disadvantage")
        room.circumstances[sheet.id] = D20Circumstance(test=kind, mode=direction)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/armor-preference")
async def set_armor_preference(room_id: str, sheet_id: str, playerKey: str, formula: str) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    if formula != "auto" and formula not in {option.key for option in sheet.armorOptions}:
        raise HTTPException(400, "Choose an available Armor Class calculation")
    staged = copy(room)
    token = copy(room.tokens[sheet.tokenId])
    token.armorPreference = None if formula == "auto" else formula
    staged.tokens = {**room.tokens, token.id: token}
    try:
        save_room_to_disk(staged)
    except (OSError, ValueError) as error:
        raise HTTPException(503, "Armor Class choice could not be saved") from error
    room.tokens = staged.tokens
    await broadcast_sheet_state(room)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/save-preference")
async def set_save_preference(room_id: str, sheet_id: str, playerKey: str, enabled: bool) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if sheet.kind != TokenKind.CHARACTER:
        raise HTTPException(400, "Only party characters have save preferences")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")

    def update(member):
        if member.sheet is None:
            member.sheet = PartyMemberSheet()
        member.sheet.askBeforeSave = enabled

    if update_party_member_config(room.id, sheet.id, update) is None:
        raise HTTPException(404, "Party member not found")
    save_room_to_disk(room)
    await broadcast_sheet_state(room)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/ready")
@gameplay_checkpoint
async def ready_action(room_id: str, sheet_id: str, playerKey: str, turnId: str,
                       request: ready.Declare | ready.Respond):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    try:
        result = await ready.take(room, player, sheet, turnId, request, resolution_operations())
    except (ActionServiceError, ResolutionServiceError) as error:
        raise HTTPException(error.status_code, error.detail) from error
    # Deliver nested decisions through the filtered sheet and prompt channels.
    if not is_dm(player) and (private_result(room, result) or {"saveChoice", "inspiration", "prompt"} & result.keys()):
        return {"outcome": result["outcome"]}
    return result


def directed_sheet(room, player, rider, mount_id, turn, bonus=False):
    encounter = room.encounter
    if mount_id is None:
        if (encounter and player.player_key != "dm"
                and encounter.controlled_mount(encounter.currentParticipantId) == rider.id):
            raise HTTPException(409, "Direct the mount from the rider’s sheet")
        return rider
    if (not encounter or encounter.turnId != turn or encounter.status != EncounterStatus.ACTIVE
            or encounter.currentParticipantId != rider.id or encounter.controlled_mount(rider.id) != mount_id
            or bonus):
        raise HTTPException(409, "Check the rider, controlled mount and current turn")
    mount = get_visible_sheet(room, player, mount_id)
    if not mount or mount.kind != TokenKind.CHARACTER or ConditionType.DEAD in mount.conditions:
        raise HTTPException(409, "Mount unavailable")
    return mount


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/step-wind")
@gameplay_checkpoint
async def take_step_wind(room_id: str, sheet_id: str, playerKey: str, turnId: str, request: step_wind.Request):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(step_wind.take(
        room, player, sheet, turnId, request, visible_sheets(room, player), action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/patient-defense")
@gameplay_checkpoint
async def take_patient_defense(room_id: str, sheet_id: str, playerKey: str, turnId: str, focused: bool):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(patient_defense.take(
        room, player, sheet, turnId, focused, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/movement")
@gameplay_checkpoint
async def take_movement_action(room_id: str, sheet_id: str, playerKey: str, turnId: str,
                               action: movement.MovementAction, bonus: bool = False,
                               mode: movement.SpeedMode | None = None, directMount: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    sheet = directed_sheet(room, player, sheet, directMount, turnId, bonus)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(movement.take(
        room, player, sheet, turnId, action, bonus, mode, action_operations(), directed=directMount is not None,
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/ride")
@gameplay_checkpoint
async def ride_mount(room_id: str, sheet_id: str, playerKey: str, turnId: str, request: riding.Request):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(riding.ride(room, player, sheet, turnId, request, action_operations()))


class LoadRequest(BaseModel, extra="forbid"):
    revision: str
    mode: loads.LoadMode | None = None
    size: str | None = None
    pounds: StrictFloat | None = None


def load_plan(room, sheet, request, turn_id):
    if sheet.kind != TokenKind.CHARACTER:
        raise HTTPException(400, "Track a party character's load")
    if not checkpoint_ready(room) or turn_id != declarations.turn(room):
        raise HTTPException(409, "Finish pending choices and check the turn")
    if request.revision != (sheet.load.revision if sheet.load else "initial"):
        raise HTTPException(409, "Check the current load")
    try:
        return loads.plan(sheet, request.mode, request.size, request.pounds)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/load")
@gameplay_checkpoint
async def update_load(room_id: str, sheet_id: str, playerKey: str, request: LoadRequest, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    state, label = load_plan(room, sheet, request, turnId)
    room.loads[sheet.id] = replace(state, revision=uuid4().hex)
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"outcome": label}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/descent-rate")
@gameplay_checkpoint
async def choose_descent_rate(room_id: str, sheet_id: str, playerKey: str, rate: int, routeId: str,
                              turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "The DM confirms the applicable descent rate")
    if (not checkpoint_ready(room) or turnId != declarations.turn(room) or not sheet.descent
            or routeId != sheet.descent.routeId or len(sheet.descentRates) < 2 or rate not in sheet.descentRates):
        raise HTTPException(409, "Check the current fall and available rates")
    state = room.descents.get(sheet.id, sheet.descent)
    room.descents[sheet.id] = replace(state, chosenRate=rate, worn=sheet.descent.worn)
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · DM selected {rate} ft per round")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"rate": rate}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/fall")
@gameplay_checkpoint
async def resolve_fall(room_id: str, sheet_id: str, playerKey: str, feet: int, entry: falling.Entry, impactId: str | None = None,
                       turnId: str | None = None, flying: bool = False, hover: bool = False):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or turnId != declarations.turn(room):
        raise HTTPException(409, "Finish pending choices and check the current turn")
    return await action_service_response(falling.resolve(
        room, player, sheet, turnId, feet, entry, flying, hover, action_operations(), impactId,
    ))


def travel_transport(room, player, actor, holds):
    if holds is None:
        return movement.Transport()
    try:
        return holds.quote(actor, [s for s in visible_sheets(room, player) if public_subject(room, s.id)])
    except ActionServiceError as error:
        raise HTTPException(error.status_code, error.detail) from error


def jump_source(key: str | None):
    if key is None:
        return None
    source = enum_value(ResourceId, key)
    if source is None:
        raise HTTPException(400, "Unknown jump source")
    return source


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/travel")
@gameplay_checkpoint
async def travel(room_id: str, sheet_id: str, playerKey: str, turnId: str, step: movement.Step,
                 spent: int, feet: int = 0, mode: movement.SpeedMode = movement.SpeedMode.SPEED,
                 difficult: bool = False, drag: bool = False, checkOnly: bool = False,
                 jumpSource: str | None = None, approach: movement.Approach = movement.Approach.STANDING, dexterity: bool = False,
                 landing: bool = False, vault: bool = False, heightInches: int = 0, directMount: str | None = None,
                 moverSize: str = "", occupantSize: str = "", passage: movement.Passage = movement.Passage.ORDINARY,
                 stopOccupied: bool = False, slippery: bool | None = None,
                 surfaceEnd: movement.SurfaceEnd | None = None, fallFeet: int | None = None,
                 fallEntry: falling.Entry | None = None, holds: movement.Holds | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    sheet = directed_sheet(room, player, sheet, directMount, turnId)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    result = await action_service_response(movement.travel(
        room, player, sheet, turnId, step, spent, feet, mode, difficult, drag, checkOnly,
        movement.Jump(approach, dexterity, landing, vault, heightInches, jump_source(jumpSource)), action_operations(),
        movement.Space(moverSize, occupantSize, passage, stopOccupied), slippery, travel_transport(room, player, sheet, holds),
        movement.SurfaceStop(surfaceEnd, fallFeet, fallEntry),
    ))
    # Directing movement never transfers the mount owner's private die choices.
    if directMount and not can_control_sheet_roll(player, sheet) and not checkpoint_ready(room):
        return {"roomId": room.id, "pending": True}
    return result


@app.get("/api/rooms/{room_id}/sheet/{sheet_id}/departure")
async def check_departure(room_id: str, sheet_id: str, playerKey: str, turnId: str,
                          departure: movement.Departure, visible: bool, leaves: bool):
    if playerKey != "dm":
        raise HTTPException(403, "Only the DM can judge departure")
    room, _, sheet = roll_context(room_id, sheet_id, playerKey)
    if not room.encounter or room.encounter.turnId != turnId or room.encounter.status != EncounterStatus.ACTIVE:
        raise HTTPException(409, "Check the current turn")
    return {"provokes": movement.departure_provokes(sheet, departure, visible, leaves)}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/opportunity")
@gameplay_checkpoint
async def opportunity_attack(room_id: str, sheet_id: str, playerKey: str, turnId: str, request: opportunity.Request):
    if playerKey != "dm":
        raise HTTPException(403, "Only the DM can confirm departure")
    room, player, mover = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    actor = get_visible_sheet(room, player, request.attacker)
    if actor is None:
        raise HTTPException(404, "Attacker not found")
    try:
        return await opportunity.react(room, player, actor, mover, turnId, request, resolution_operations())
    except (ActionServiceError, ResolutionServiceError) as error:
        raise HTTPException(error.status_code, error.detail) from error


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/dismiss-timed-cast")
@gameplay_checkpoint
async def dismiss_timed_cast(room_id: str, sheet_id: str, playerKey: str, castId: str, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or turnId != declarations.turn(room):
        raise HTTPException(409, "Finish pending decisions and check the current turn")
    await action_service_response(timed_spells.dismiss(room, player, sheet, castId, action_operations()))
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/dismiss-defense")
@gameplay_checkpoint
async def dismiss_defense(room_id: str, sheet_id: str, playerKey: str, turnId: str):
    from dnd_board.rules.shared.condition_effects import condition_blocks_all_actions
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or not sheet.hitDefense or turnId != declarations.turn(room):
        raise HTTPException(409, "No current defense to dismiss")
    if any(condition_blocks_all_actions(c) for c in sheet.conditions if c not in sheet.suppressedConditions):
        raise HTTPException(409, "Cannot dismiss a spell while Incapacitated")
    defenses.set_defense(room, player, sheet, None)
    await after_checkpoint(broadcast_room_state)(room)
    return {"roomId": room.id}


def first_aid_target(room, player, actor, target_id, confirmed):
    # Older snapshots can have zero HP without a matching condition overlay.
    if actor.hp.current <= 0 or ConditionType.DEAD in actor.conditions:
        raise HTTPException(409, "A character at zero HP or dead cannot give first aid")
    target = get_visible_sheet(room, player, target_id)
    if not confirmed:
        raise HTTPException(400, "Confirm you can reach the patient to give first aid")
    knocked_out = (target and target.knockoutResting is not None and target.hp.current > 0
                   and ConditionType.DEAD not in target.conditions)
    if (not target or target.id == actor.id or actor.kind != TokenKind.CHARACTER
            or not (can_stabilize(target) or knocked_out)):
        raise HTTPException(409, "Choose another living character at 0 HP or knocked out")
    if target.deathSaves and target.deathSaves.stable:
        raise HTTPException(409, "This character is already Stable")
    return target


@app.get("/api/improvised-options")
async def improvised_options():
    return improvised.choices()


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/improvised")
@gameplay_checkpoint
async def improvise(room_id: str, sheet_id: str, playerKey: str, request: improvised.Use,
                    targets: str, turnId: str | None = None, intent: str = ""):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    return await action_service_response(improvised.take(room, player, sheet, request, turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/influence")
@gameplay_checkpoint
async def take_influence(room_id: str, sheet_id: str, playerKey: str, request: influence.Appeal,
                         turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    return await action_service_response(influence.take(
        room, player, sheet, request, visible_sheets(room, player), turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/hide")
@gameplay_checkpoint
async def take_hide(room_id: str, sheet_id: str, playerKey: str, request: hiding.Attempt | hiding.Search,
                    turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    return await action_service_response(hiding.take(
        room, player, sheet, request, visible_sheets(room, player), turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/hide/end")
@gameplay_checkpoint
async def end_hide(room_id: str, sheet_id: str, playerKey: str, revision: str,
                   reason: Literal["Noise louder than a whisper", "Enemy found", "DM correction"]):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player) and reason != "Noise louder than a whisper":
        raise HTTPException(403, "Only the DM confirms discovery or a correction")
    if not checkpoint_ready(room) or not sheet.hidden or sheet.hidden.revision != revision:
        raise HTTPException(409, "Check the current Hide and pending decisions")
    hiding.end(room, sheet, player.player_key, reason)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/first-aid")
@gameplay_checkpoint
async def give_first_aid(room_id: str, sheet_id: str, playerKey: str, targetSheetId: str,
                         confirmed: bool, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or turnId != declarations.turn(room):
        raise HTTPException(409, "Finish pending decisions and check the current turn")
    target = first_aid_target(room, player, sheet, targetSheetId, confirmed)
    return await action_service_response(create_first_aid_action(room, player, sheet, target, turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/help")
@gameplay_checkpoint
async def take_help(room_id: str, sheet_id: str, playerKey: str, turnId: str, request: assistance.Request | assistance.Distract):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(assistance.take(room, player, sheet, turnId, request, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/help/{grant_id}/allies")
@gameplay_checkpoint
async def correct_allies(room_id: str, sheet_id: str, playerKey: str, turnId: str, grant_id: str, request: assistance.Allies):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    try:
        return assistance.correct(room, player, sheet, turnId, grant_id, request, visible_sheets(room, player))
    except ActionServiceError as error:
        raise HTTPException(error.status_code, error.detail) from error


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/help/{grant_id}/dismiss")
@gameplay_checkpoint
async def dismiss_help(room_id: str, sheet_id: str, playerKey: str, turnId: str, grant_id: str):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(assistance.dismiss(room, player, sheet, turnId, grant_id))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/dodge")
@gameplay_checkpoint
async def take_dodge(room_id: str, sheet_id: str, playerKey: str, turnId: str, directMount: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    sheet = directed_sheet(room, player, sheet, directMount, turnId)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(dodge.take(room, player, sheet, turnId, action_operations(), directed=directMount is not None))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/unarmed")
@gameplay_checkpoint
async def unarmed_action(room_id: str, sheet_id: str, playerKey: str, request: unarmed.Move,
                         turnId: str | None = None, bonus: bool = False, flurryStrike: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    target = get_visible_sheet(room, player, sanitize_identifier(request.target))
    if target is None or target.id == sheet.id:
        raise HTTPException(400, "Choose another creature")
    if request.action in unarmed.STRIKES:
        try:
            weapon_range.check_reach(5, request.distanceFeet, None)
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    result = await action_service_response(unarmed.perform(
        room, player, sheet, target, request.action, turnId, action_operations(), dc_ability=request.dcAbility, bonus=bonus, sequence=flurryStrike,
    ))
    if not room.pending_save and not room.pending_inspiration:
        await after_checkpoint(broadcast_sheet_state)(room)
    return result


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/flurry/end")
@gameplay_checkpoint
async def end_flurry(room_id: str, sheet_id: str, playerKey: str, flurryStrike: str, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or turnId != declarations.turn(room):
        raise HTTPException(409, "Finish pending decisions and check the turn")
    try:
        flurry.end(room, sheet, flurryStrike)
    except ActionServiceError as error:
        raise HTTPException(error.status_code, error.detail) from error
    record_event(room, player, sheet.id, "unarmed", f"{sheet.name} ended Flurry of Blows early")
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/save-choices/{decision_id}")
@gameplay_checkpoint
async def respond_to_save(room_id: str, decision_id: str, playerKey: str, fail: bool | None = None, ability: str | None = None, knockout: bool | None = None) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    pending = room.pending_save
    if pending is None or pending.id != decision_id:
        raise HTTPException(404, "Saving throw choice expired")
    key = normalize_player_key(playerKey, room.id)
    player = Player("save-choice", key, key, None, room.id)
    if not can_control_sheet_roll(player, pending.request.sheet):
        raise HTTPException(403, "Only the character owner or DM can make this choice")
    if pending.request.knockout:
        if knockout is None or fail is not None or ability is not None:
            raise HTTPException(400, "Choose whether to knock out the target")
        fail = knockout
    elif fail is None or knockout is not None:
        raise HTTPException(400, "Choose whether to fail the saving throw")
    options = pending.request.abilities
    selected = enum_value(AbilityType, ability) if ability else None
    if (ability is not None or (options and not fail)) and selected not in options:
        raise HTTPException(400, "Choose an available saving throw")
    room.pending_save = None
    try:
        result = await pending.resume(fail, selected or pending.request.ability)
        if room.encounter and room.encounter.status == EncounterStatus.TRANSITIONING:
            await resume_turn_transition(room, all_room_sheets(room), encounter_operations())
        if not is_dm(player) and (private_result(room, result) or any(
            k in result for k in ("saveChoice", "prompt", "inspiration")
        )):
            return sheet_state_message(room, player)
        return result
    except (ActionServiceError, ResolutionServiceError) as error:
        raise HTTPException(error.status_code, error.detail) from error


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/rolls/saving-throw")
@gameplay_checkpoint
async def roll_sheet_saving_throw(
    room_id: str, sheet_id: str, playerKey: str, ability: str,
    difficultyClass: int | None = None, skill: str | None = None, tool: str | None = None,
    task: int | None = None, intent: str = ""
) -> dict[str, Any]:
    if tool is not None or task is not None:
        raise HTTPException(400, "Tools apply only to ability checks")
    if skill is not None:
        raise HTTPException(400, "Skills apply only to ability checks")
    return await create_saving_throw_roll(room_id, sheet_id, playerKey, ability, difficultyClass)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/rolls/death-saving-throw")
@gameplay_checkpoint
async def roll_sheet_death_saving_throw(room_id: str, sheet_id: str, playerKey: str) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    response = await action_service_response(
        create_death_saving_throw_action(room, player, sheet, action_operations())
    )
    if "roll" in response:
        await after_checkpoint(broadcast_sheet_state)(room)
    return response


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/resources/{resource_id}/rolls/{action_id}")
@gameplay_checkpoint
async def roll_sheet_resource_action(room_id: str, sheet_id: str, resource_id: str, action_id: str, playerKey: str, turnId: str | None = None, intent: str = "") -> dict[str, Any]:
    return await create_resource_roll(room_id, sheet_id, playerKey, resource_id, action_id, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/abilities/{ability_id}/rolls/{action_id}")
@gameplay_checkpoint
async def roll_sheet_ability_action(room_id: str, sheet_id: str, ability_id: str, action_id: str, playerKey: str, turnId: str | None = None, intent: str = "", targets: str | None = None, distanceFeet: int | None = None, weaponOption: str | None = None, reviewSight: bool = False) -> dict[str, Any]:
    return await create_ability_roll(room_id, sheet_id, playerKey, ability_id, action_id, turnId, weaponOption)


@app.post("/api/rooms/{room_id}/dice")
async def roll_ad_hoc_dice(room_id: str, playerKey: str, dice: str = "d20", count: int = 1) -> dict[str, Any]:
    return await create_ad_hoc_dice_roll(room_id, playerKey, dice, count)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/rolls/clear")
async def clear_sheet_rolls(room_id: str, sheet_id: str, playerKey: str) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-clear-rolls", name="Sheet Rolls", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot clear this sheet's rolls")

    remove_pending_rolls_for_token(room, sheet.tokenId, keep_timed=True)
    if is_dm(player) and sheet.kind == TokenKind.ASSET:
        # Resolved cards are projected from the live log. Keep the log itself.
        for entry in room.roll_history:
            if entry.resolution and entry.roll.tokenId == sheet.tokenId:
                entry.cardCleared = True
        await broadcast_sheet_state(room)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/resources/{resource_id}")
@gameplay_checkpoint
async def update_sheet_resource(room_id: str, sheet_id: str, resource_id: str, playerKey: str, currentUses: int) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-resource", name="Sheet Tracker", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot update this sheet")

    resource = next((candidate for candidate in sheet.resources if sanitize_identifier(candidate.id) == sanitize_identifier(resource_id)), None)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found")

    if resource.resource == ResourceId.HEROIC_INSPIRATION and not is_dm(player):
        raise HTTPException(403, "Only the DM can adjust Heroic Inspiration")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision before adjusting sheet resources")
    adjusted = adjust_resource(
        ResourceState(resource.resource, resource.currentUses, resource.maxUses),
        currentUses,
    ).current
    room.resource_uses.setdefault(sheet.tokenId, {})[resource.id] = adjusted
    record_event(room, player, sheet.id, "resource", f"{sheet.name} · {resource.name} {resource.currentUses} → {adjusted}")
    if adjusted == 0 and room.prepared_proactive_resources.get(sheet.id) == resource.resource:
        room.prepared_proactive_resources.pop(sheet.id, None)
    save_room_to_disk(room)
    await log_action_note(
        room,
        sheet,
        player,
        resource.name,
        f"Resource adjusted to {adjusted}/{resource.maxUses}",
        DiceType.D20,
        [],
        action_operations(),
    )
    await after_checkpoint(broadcast_room_state)(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    updated = get_visible_sheet(room, player, sheet.id)
    return {"roomId": room.id, "sheet": project_sheet(updated) if updated else project_sheet(sheet)}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/resources/{resource_id}/prepare")
async def prepare_sheet_resource(room_id: str, sheet_id: str, resource_id: str, playerKey: str, prepared: bool) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player(id="http-sheet-resource", name="Sheet Resource", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot prepare this sheet's resource")
    resource = next((item for item in sheet.resources if sanitize_identifier(item.id) == sanitize_identifier(resource_id)), None)
    if resource is None or RESOURCE_DEFINITIONS[resource.resource].proactiveReroll is None:
        raise HTTPException(status_code=400, detail="Resource does not support proactive use")
    if prepared:
        if resource.currentUses < 1:
            raise HTTPException(status_code=409, detail="No resource uses remain")
        room.prepared_proactive_resources[sheet.id] = resource.resource
    else:
        room.prepared_proactive_resources.pop(sheet.id, None)
    await broadcast_sheet_state(room)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/level")
@gameplay_checkpoint
async def update_sheet_level(room_id: str, sheet_id: str, playerKey: str, delta: int, className: str = "fighter") -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-level", name="DM", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    if not is_dm(player):
        raise HTTPException(status_code=403, detail="Only the DM can level sheets")

    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    class_type = enum_value(ClassType, className)
    if class_type not in SUPPORTED_CLASS_TYPES:
        raise HTTPException(status_code=400, detail="Invalid class")

    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    try:
        updated_member = level_character(
            room,
            sheet,
            class_type,
            delta,
            progression_operations(),
        )
    except ProgressionServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error

    record_event(room, player, updated_member.id, "progression", f"{updated_member.name} updated progression")
    await after_checkpoint(broadcast_sheet_state)(room)
    updated_sheet = get_visible_sheet(room, player, updated_member.id)
    return {"roomId": room.id, "sheet": project_sheet(updated_sheet) if updated_sheet else None}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/choices/{choice_id}")
async def update_sheet_progression_choice(room_id: str, sheet_id: str, choice_id: str, playerKey: str, payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-choice", name="Sheet Choice", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot update this sheet")

    values = payload.get("values", []) if isinstance(payload, dict) else []
    if not isinstance(values, list):
        raise HTTPException(status_code=400, detail="Choice values must be a list")

    choice = parse_progression_choice_id(choice_id)
    if choice is None:
        raise HTTPException(status_code=400, detail="Invalid progression choice")
    async def commit(roll=None):
        try:
            updated_member = apply_progression_selection(
                room,
                sanitize_identifier(sheet_id),
                choice,
                [str(value) for value in values],
                progression_operations(),
                chosen_die=roll.dice[0] if roll else None,
            )
        except ProgressionServiceError as error:
            raise HTTPException(status_code=error.status_code, detail=error.detail) from error

        pending = next((c for c in sheet.pendingChoices if c.id == enum_key(choice)), None)
        label = pending.label if pending else enum_label(choice)
        options = {option.value: option.label for option in pending.options} if pending else {}
        selected = [options.get(str(value).removeprefix("feat:")) for value in values]
        detail = " · " + ", ".join(selected) if selected and all(selected) else ""
        if roll:
            detail += f" · {roll.die} rolled {roll.dice[0]}"
            if roll.dieReplacements:
                detail += f" (Heroic Inspiration replaced {roll.dieReplacements[0].original})"
        record_event(room, player, updated_member.id, "progression", f"{updated_member.name} · {label}{detail}")
        save_room_to_disk(room)
        updated_sheet = get_visible_sheet(room, player, updated_member.id)
        return {"roomId": room.id, "sheet": project_sheet(updated_sheet) if updated_sheet else None}

    from dnd_board.rules.progression import HitPointChoiceOption, ProgressionChoiceId, progression_rule
    if (choice == ProgressionChoiceId.HIT_POINT_INCREASE and len(values) == 1
            and enum_value(HitPointChoiceOption, values[0]) == HitPointChoiceOption.ROLL
            and available(room, sheet)):
        import random

        member = next((m for m in room.party.members if m.id == sheet.id), None) if room.party else None
        if member and member.sheet:
            rule = progression_rule(choice, sheet.classes, {}, member.sheet.progressionGrants)
            if rule is not None:
                sides = rule.choices[0].hitDie
                roll = single_die(sheet, "Level-up Hit Points", sides, random.randint(1, sides))
                return await offer_inspiration(room, sheet, roll, commit)
    return await commit()


@app.post("/api/rooms/{room_id}/short-rest-target")
@gameplay_checkpoint
async def set_short_rest_target(room_id: str, playerKey: str, target: int | None = Query(None, ge=0, le=MAX_SHORT_REST_TARGET)):
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-rest-target", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can change the Short Rest target")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    room.short_rest_target = target
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"target": target}


class RestIntervalCorrection(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    participants: list[str]
    elapsedMinutes: StrictInt


@app.post("/api/rooms/{room_id}/sheet/rest/interval")
@gameplay_checkpoint
async def correct_rest_interval(room_id: str, playerKey: str, correction: RestIntervalCorrection):
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-rest-interval", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can correct Long Rest timing")
    progress = room.rest_progress
    if room.encounter or not checkpoint_ready(room) or progress.interruptions:
        raise HTTPException(409, "Finish the encounter, decisions or resumed rest first")
    if correction.revision != progress.revision:
        raise HTTPException(409, "Rest progress changed. Refresh the rest panel")
    party = [s for s in visible_sheets(room, player) if s.kind == TokenKind.CHARACTER]
    selected = [s for s in party if s.id in correction.participants]
    if not selected or len(selected) != len(correction.participants):
        raise HTTPException(400, "Select party characters once each")
    try:
        room.rest_progress = progress.set_interval(tuple(correction.participants), correction.elapsedMinutes, uuid4().hex)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    names = ", ".join(rest_name(s, party) for s in selected)
    record_event(room, player, "", "restTiming",
                 f"Corrected time since Long Rest · {correction.elapsedMinutes} min · {names}")
    await after_checkpoint(broadcast_sheet_state)(room)
    return sheet_state_message(room, player)


class RestHitDieRequest(BaseModel):
    sheetId: str
    resourceId: str
    count: StrictInt


class RestReport(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    participants: list[str]
    cause: rest_timing.Interruption | None = None
    minutes: StrictInt | None = None
    resume: StrictBool = False
    abandon: StrictBool = False
    sequential: StrictBool = False
    meditate: StrictBool = False
    mountsRested: StrictBool = False
    knockoutSeconds: StrictInt | None = Field(default=None, ge=1, le=rest_timing.HOUR_SECONDS)
    lightMinutes: dict[str, StrictInt] | None = None
    hitDice: list[RestHitDieRequest] = []


def elapse_time(room: Room, seconds: int, *, planned: rest_timing.RestProgress | None = None):
    # The rest plan has already applied elapsed time and new completion waits.
    room.rest_progress = planned or room.rest_progress.advance(seconds, uuid4().hex)
    if not seconds:
        return
    for key, state in room.knockouts.items():
        if state.resting:
            elapsed = min(rest_timing.HOUR_SECONDS, state.restSeconds + seconds)
            room.knockouts[key] = replace(state, restSeconds=elapsed)
    influence.expired(room)
    elapse_items(room, seconds)
    timed_spells.elapse(room, seconds // rest_timing.ROUND_SECONDS, character_state_persistence())
    if not room.encounter:
        # A knockout rest can finish with less than a minute left on the clock.
        rounds = seconds // rest_timing.ROUND_SECONDS
        room.ground_hits.clear()
        for key, patch in list(room.ground_oil.items()):
            if patch.lit:
                patch.remaining -= rounds
                patch.revision = uuid4().hex
                if patch.remaining <= 0:
                    del room.ground_oil[key]
        room.coatings = {key: replace(coating, turns=coating.turns - rounds)
                         for key, coating in room.coatings.items() if coating.turns > rounds}
        room.active_casts.clear()
    for caster, active in list(room.active_concentrations.items()):
        if active.markHours:
            hours, active.markSpentSeconds = divmod(active.markSpentSeconds + seconds, rest_timing.HOUR_SECONDS)
            active.markHours -= hours
            if active.markHours <= 0:
                clear_active_concentration(room, caster, character_state_persistence())
        # Movement permissions follow elapsed rounds, including turns spent outside the queue.
        elif (not room.encounter or active.movementSpell) and (effect := active.timed):
            effect.remaining -= seconds // rest_timing.ROUND_SECONDS
            if effect.remaining <= 0:
                clear_active_concentration(room, caster, character_state_persistence())


def commit_rest_time(room, player, timing):
    if timing.note:
        record_event(room, player, "", "restTiming", timing.note)
    elapse_time(room, timing.progress.trackedSeconds - room.rest_progress.trackedSeconds, planned=timing.progress)


class VoyageRequest(BaseModel):
    model_config = {"extra": "forbid"}
    vessel: vessels.Vessel
    propulsion: vessels.Propulsion
    wind: vessels.Wind
    current: vessels.Current
    crew: StrictInt = Field(ge=1, le=2**53 - 1)
    passengers: StrictInt
    cargo: StrictFloat
    private: StrictBool
    dailyHours: StrictInt
    currentMph: StrictFloat | None = Field(default=None, le=2**36)
    towMph: StrictFloat | None = Field(default=None, le=2**36)


class DraftRequest(BaseModel):
    model_config = {"extra": "forbid"}
    vehicle: draft.Vehicle
    team: dict[draft.Animal, StrictInt]
    payload: StrictFloat


class JourneyStart(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    participants: list[str]
    terrain: journey.Terrain
    pace: journey.Pace | None = None
    voyage: VoyageRequest | None = None
    draft: DraftRequest | None = None
    road: StrictBool = False
    equipped: StrictBool = False
    halfSpeed: StrictBool = False
    bypass: StrictBool = False
    mounted: StrictBool = False
    # Keep browser integers exact, including eight hours at Fast pace (16/15 × Speed).
    sustainedSpeed: StrictInt | None = Field(default=None, le=(2**53 - 1) * 15 // 16)
    sustainedMinutes: StrictInt | None = Field(default=None, le=2**53 - 1)
    altitude: StrictInt = 0
    acclimated: list[str] = []
    natives: list[str] = []


class TravelDay(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    newDay: StrictBool


class JourneyEnd(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    unit: journey.Unit
    count: StrictInt


class JourneyCancel(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    cancel: StrictBool


@app.post("/api/rooms/{room_id}/journey/distance")
async def encounter_distance(room_id: str, playerKey: str, revision: str):
    # Private DM roll. It neither places tokens nor starts an encounter.
    import random
    room = get_or_create_room(sanitize_room_id(room_id))
    if normalize_player_key(playerKey, room.id) != "dm":
        raise HTTPException(403, "Only the DM can roll encounter distance")
    progress = room.rest_progress
    if not progress.stage or revision != progress.revision:
        raise HTTPException(409, "Check the current travel stage")
    row = journey.TERRAIN[progress.stage.terrain]
    dice = [random.randint(1, row.sides) for _ in range(row.count)]
    return {"dice": dice, "feet": sum(dice) * 10}


@app.post("/api/rooms/{room_id}/journey")
@gameplay_checkpoint
async def change_journey(room_id: str, playerKey: str, request: JourneyStart | JourneyEnd | JourneyCancel | TravelDay):
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-journey", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can record travel")
    progress = room.rest_progress
    if room.encounter or not checkpoint_ready(room) or progress.interruptions or room.proposals:
        raise HTTPException(409, "Finish combat, pending decisions, reviews or the resumed rest first")
    if request.revision != progress.revision:
        raise HTTPException(409, "Travel changed. Refresh before trying again")
    stage = progress.stage
    try:
        if isinstance(request, TravelDay):
            if stage or not request.newDay or not progress.travelMinutes:
                raise HTTPException(409, "Finish travel and confirm the next day")
            room.rest_progress = replace(progress, revision=uuid4().hex, travelMinutes={}, sustainedTravel=None, waterMinutes=0)
            record_event(room, player, "", "journey", "New travel day · cleared travel hours")
            await after_checkpoint(broadcast_sheet_state)(room)
            return {"summary": "New travel day"}
        if isinstance(request, JourneyStart):
            if stage:
                raise HTTPException(409, "Already traveling")
            party = [s for s in visible_sheets(room, player) if s.kind == TokenKind.CHARACTER]
            group = [s for s in party if s.id in request.participants]
            if not group or len(group) != len(request.participants):
                raise ValueError("Select party travelers once each")
            if any(ConditionType.DEAD in s.conditions for s in group):
                raise ValueError("Select living travelers")
            stage = journey.Stage(tuple(request.participants), request.terrain, request.pace, request.road,
                                  request.equipped, request.halfSpeed, request.bypass, request.mounted,
                                  request.altitude, tuple(request.acclimated), tuple(request.natives),
                                  request.sustainedSpeed, request.sustainedMinutes,
                                  voyage=vessels.Voyage(**request.voyage.model_dump()) if request.voyage else None,
                                  draft=draft.Draft(**request.draft.model_dump()) if request.draft else None)
            stage.validate(progress.mountMinutes, progress.waterMinutes)
            room.rest_progress = replace(progress, revision=uuid4().hex, stage=stage)
            detail = "Started · " + ", ".join(rest_name(s, party) for s in group)
        elif not stage:
            raise HTTPException(409, "No travel in progress")
        elif isinstance(request, JourneyCancel):
            if not request.cancel:
                raise ValueError("Confirm cancellation")
            room.rest_progress = replace(progress, revision=uuid4().hex, stage=None)
            detail = "Canceled without recording time"
        else:
            living = {s.id for s in visible_sheets(room, player)
                      if s.kind == TokenKind.CHARACTER and ConditionType.DEAD not in s.conditions}
            if not living.issuperset(stage.participants):
                raise ValueError("Travelers changed. Cancel and select living travelers")
            minutes, distance = stage.measure(request.unit, request.count, progress.mountMinutes,
                                              progress.travelMinutes, progress.sustainedTravel, progress.waterMinutes)
            totals, due = stage.advance(progress.travelMinutes, minutes)
            left = progress.mountMinutes - minutes if stage.mounted else progress.mountMinutes
            run = stage.sustained(progress.sustainedTravel)
            room.rest_progress = replace(progress, stage=None, mountMinutes=left, travelMinutes=totals, marchSaves=due,
                                         waterMinutes=progress.waterMinutes + (minutes if stage.voyage else 0),
                                         sustainedTravel=replace(run, minutes=run.minutes + minutes) if run else None)
            elapse_time(room, minutes * rest_timing.MINUTE_SECONDS)
            detail = f"{distance} · {minutes} min"
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    mode = " · Mounted ×2" if stage.mounted else ""
    if stage.draft:
        mode += f" · {stage.draft.label}"
    if stage.sustainedSpeed:
        mode += f" · Sustained Speed {stage.sustainedSpeed} ft"
    if stage.altitude >= 10000:
        mode += f" · {stage.altitude} ft elevation"
    method = stage.voyage.label if stage.voyage else stage.pace
    summary = f"Travel · {stage.terrain} · {method}{mode} · {detail}"
    record_event(room, player, "", "journey", summary)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"summary": summary}


@app.post("/api/rooms/{room_id}/journey/{sheet_id}/save")
@gameplay_checkpoint
async def resolve_march(room_id: str, sheet_id: str, playerKey: str, revision: str):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    progress = room.rest_progress
    if (not checkpoint_ready(room) or revision != progress.revision
            or not progress.marchSaves or progress.marchSaves[0] != sheet.id):
        raise HTTPException(409, "Check the next travel save")
    return await action_service_response(exposure.march_save(room, player, sheet, action_operations()))


class TimeAdvance(BaseModel):
    model_config = {"extra": "forbid"}
    revision: str
    minutes: StrictInt


@app.post("/api/rooms/{room_id}/time")
@gameplay_checkpoint
async def advance_time(room_id: str, playerKey: str, request: TimeAdvance):
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-time", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can advance time")
    if room.encounter or not checkpoint_ready(room) or room.rest_progress.interruptions:
        raise HTTPException(409, "Finish the encounter, decisions or resumed rest first")
    if room.rest_progress.stage:
        raise HTTPException(409, "Finish or cancel travel first")
    if request.revision != room.rest_progress.revision:
        raise HTTPException(409, "Time changed. Refresh before advancing again")
    if not 1 <= request.minutes <= 1440:
        raise HTTPException(400, "Enter 1 to 1440 whole minutes")
    elapse_time(room, request.minutes * rest_timing.MINUTE_SECONDS)
    record_event(room, player, "", "time", f"Time advanced · {request.minutes} min")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/rest")
@gameplay_checkpoint
async def rest_room_sheets(
    room_id: str,
    playerKey: str,
    rest: str,
    hitDice: list[RestHitDieRequest] | RestReport = Body(default_factory=list),
) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-rest", name="DM", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    if not is_dm(player):
        raise HTTPException(status_code=403, detail="Only the DM can rest sheets")

    rest_type = parse_rest_type(rest)
    if rest_type is None:
        raise HTTPException(status_code=400, detail="Invalid rest type")
    if room.encounter is not None:
        raise HTTPException(status_code=409, detail="End the encounter before resting")
    if room.pending_rest is not None:
        raise HTTPException(status_code=409, detail="Finish the pending rest choices first")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions before resting")
    sheets = [sheet for sheet in visible_sheets(room, player) if sheet.kind == TokenKind.CHARACTER]
    party = sheets
    progress = room.rest_progress
    report = hitDice if isinstance(hitDice, RestReport) else None
    if (report and report.revision != progress.revision) or (not report and progress.interruptions):
        raise HTTPException(409, "Rest progress changed. Refresh the rest panel")
    participants = None
    if report:
        hitDice = report.hitDice
        participants = tuple(report.participants)
        if report.abandon and participants:
            raise HTTPException(400, "End the whole resumed attempt without selecting participants")
        if not report.abandon:
            eligible = {s.id for s in sheets if can_benefit_from_rest(s)}
            if progress.interruptions:
                eligible.intersection_update(progress.participants)
            if not participants or len(set(participants)) != len(participants) or not eligible.issuperset(participants):
                raise HTTPException(409, "Check the eligible rest participants")
            sheets = [s for s in sheets if s.id in participants]
    resting = tuple(s.id for s in sheets if can_benefit_from_rest(s))
    if not resting and not (report and report.abandon):
        raise HTTPException(409, "No eligible rest participants")
    meditation = None
    if report and report.meditate:
        durations = {meditation_minutes(s) for s in sheets}
        if report.abandon or len(durations) != 1 or None in durations:
            raise HTTPException(400, "Select characters with the same meditation duration")
        meditation = durations.pop()
    credit = 0
    if report and report.knockoutSeconds is not None:
        if report.mountsRested or report.abandon:
            raise HTTPException(400, "Count knockout time only for the selected characters")
        credit = min(s.knockout.restSeconds if s.knockoutResting else 0 for s in sheets)
        if credit != report.knockoutSeconds:
            raise HTTPException(409, "Check uninterrupted knockout time for all selected characters")
    try:
        timing = rest_timing.plan(progress, rest_type, uuid4().hex, resting,
                                  report.cause if report else None, report.minutes if report else None,
                                  report.resume if report else False, report.abandon if report else False,
                                  knockout_seconds=credit, meditation=meditation,
                                  light=report.lightMinutes if report else None)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    if report and report.mountsRested:
        if report.cause or not timing.benefit:
            raise HTTPException(400, "Confirm a completed rest for the mounts")
        timing = replace(timing, progress=replace(timing.progress, mountMinutes=60),
                         note=f"{timing.note or enum_label(rest_type)} · Mounts rested")
    if report and report.lightMinutes is not None:
        total = progress.minutes + timing.elapsed
        details = []
        for sheet in sheets:
            light = report.lightMinutes[sheet.id]
            details.append(f"{rest_name(sheet, party)} ({total - light} min asleep, {light} min light activity)")
        timing = replace(timing, note=f"{timing.note or 'Long Rest'} · " + ", ".join(details))
    elif participants and (timing.note or len(sheets) < len(party)):
        names = ", ".join(rest_name(s, party) for s in sheets)
        detail = timing.note or f"{enum_label(rest_type)} participants"
        timing = replace(timing, note=f"{detail} · {names}")
    sequential = report and report.sequential
    if sequential and hitDice:
        raise HTTPException(400, "Choose either preset counts or one die at a time")
    if timing.benefit != RestType.SHORT_REST and (hitDice or sequential):
        raise HTTPException(status_code=400, detail="Hit Dice require Short Rest benefits")
    if timing.benefit is None:
        # The automatic Short Rest from a knockout can itself be interrupted.
        from dnd_board.application.knockout import interrupt
        for key in participants:
            interrupt(room, key)
        commit_rest_time(room, player, timing)
        save_room_to_disk(room)
        await after_checkpoint(broadcast_sheet_state)(room)
        return sheet_state_message(room, player)
    rest_type = timing.benefit
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    spends_by_sheet: dict[str, list[HitDieSpend]] = {}
    for requested in hitDice:
        sheet = sheets_by_id.get(requested.sheetId)
        resource_id = enum_value(ResourceId, requested.resourceId)
        if sheet is None or resource_id is None:
            raise HTTPException(status_code=400, detail="Invalid Short Rest Hit Die selection")
        spends_by_sheet.setdefault(sheet.id, []).append(HitDieSpend(resource_id, requested.count))
    try:
        for sheet in sheets:
            validate_hit_die_spends(sheet, spends_by_sheet.get(sheet.id, []))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    # Non-resting allies can still receive a grant from a resting character.
    pending_rest = prepare_rest(party, rest_type, player.player_key, spends_by_sheet, participants=participants)
    pending_rest.timing = timing
    if sequential:
        pending_rest.diceQueue = [s.id for s in sheets if inspiration_rest.has_dice(s)]
    # Keep intermediate recovery logs out of the save until all grants are settled.
    room.pending_rest = pending_rest
    if pending_rest.prompts:
        await broadcast_rest_prompts(room)
        return sheet_state_message(room, player)

    return await complete_room_rest(room, player, pending_rest)


class RestGrantResponse(BaseModel):
    targetSheetIds: list[str]


@app.post("/api/rooms/{room_id}/sheet/rest/prompts/{prompt_id}/respond")
@gameplay_checkpoint
async def respond_to_rest_grant_prompt(
    room_id: str,
    prompt_id: str,
    playerKey: str,
    response: RestGrantResponse,
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player(id="http-rest-prompt", name="Rest Prompt", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    pending = room.pending_rest
    prompt = pending.prompts.get(sanitize_identifier(prompt_id)) if pending is not None else None
    if pending is None or prompt is None:
        raise HTTPException(status_code=404, detail="Rest prompt not found")
    if not is_dm(player) and prompt.ownerPlayerKey != player.player_key:
        raise HTTPException(status_code=403, detail="Cannot answer this rest prompt")
    try:
        choose_rest_grant(pending, prompt.id, response.targetSheetIds)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if rest_ready_to_commit(pending):
        pending.committing = True
        initiator = Player(id="http-sheet-rest", name="DM", player_key=pending.initiatorPlayerKey, websocket=None, room_id=room.id)
        await complete_room_rest(room, initiator, pending)
        return sheet_state_message(room, player)
    await broadcast_rest_prompts(room)
    return sheet_state_message(room, player)


class RestDiceResponse(BaseModel):
    model_config = {"extra": "forbid"}
    resource: str | None  # Explicit null finishes the current character.


@app.post("/api/rooms/{room_id}/sheet/rest/dice/{choice_id}")
@gameplay_checkpoint
async def respond_to_rest_dice(room_id: str, choice_id: str, playerKey: str, response: RestDiceResponse):
    room = get_or_create_room(sanitize_room_id(room_id))
    pending = room.pending_rest
    if not pending or choice_id != pending.diceChoice:
        raise HTTPException(404, "Hit Die choice expired")
    key = normalize_player_key(playerKey, room.id)
    sheet = next(s for s in all_room_sheets(room) if s.id == pending.diceQueue[0])
    if key not in ("dm", sheet.owner):
        raise HTTPException(403, "Cannot spend another character's Hit Dice")
    if response.resource is None:
        pending.diceQueue.pop(0)
        pending.diceChoice = None
        initiator = Player("http-sheet-rest", "DM", pending.initiatorPlayerKey, None, room.id)
        await complete_room_rest(room, initiator, pending)
    else:
        resource = enum_value(ResourceId, response.resource)
        if resource is None:
            raise HTTPException(400, "Unknown Hit Die")
        try:
            await inspiration_rest.choose_die(room, sheet, resource)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        if not room.pending_inspiration:
            await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


async def complete_room_rest(
    room: Room, player: Player, pending_rest: PendingRest,
    rolls: dict[str, dict[ResourceId, RollPayload]] | None = None,
) -> dict[str, Any]:
    if pending_rest.diceQueue:
        pending_rest.diceChoice = uuid4().hex
        await after_checkpoint(broadcast_sheet_state)(room)
        return sheet_state_message(room, player)
    rest_type = pending_rest.restType
    party = [sheet for sheet in visible_sheets(room, player) if sheet.kind == TokenKind.CHARACTER]
    sheets = [s for s in party if pending_rest.participants is None or s.id in pending_rest.participants]
    try:
        for sheet in sheets:
            validate_hit_die_spends(sheet, pending_rest.hitDiceBySheet.get(sheet.id, []))
    except ValueError as error:
        room.pending_rest = None
        await broadcast_rest_prompts(room)
        raise HTTPException(status_code=409, detail=f"Rest state changed; start the rest again: {error}") from error

    if rest_type == RestType.SHORT_REST and pending_rest.hitDiceBySheet and rolls is None:
        result = await inspiration_rest.stage_hit_dice(
            room, sheets, pending_rest, lambda selected: complete_room_rest(room, player, pending_rest, selected),
        )
        return result if result is not None else sheet_state_message(room, player)

    for sheet in sheets:
        if not can_benefit_from_rest(sheet):
            continue
        recovered_resources = reset_character_for_rest(room, sheet, rest_type, character_state_persistence())
        if recovered_resources:
            recovery_summary = ", ".join(
                f"{resource.label} {resource.current}/{resource.maximum}"
                for resource in recovered_resources
            )
            await log_action_note(
                room, sheet, player, enum_label(rest_type),
                f"Resources recovered: {recovery_summary}", DiceType.D20, [], action_operations(),
            )
        if rest_type == RestType.LONG_REST:
            restored_hp = room.hit_points.get(sheet.tokenId, sheet.hp.current)
            await log_action_note(
                room, sheet, player, enum_label(rest_type),
                f"Hit Points restored: {sheet.hp.current} to {restored_hp}",
                DiceType.D20, [], action_operations(),
            )
            continue
        selected = pending_rest.diceResults.get(sheet.id) or list((rolls or {}).get(sheet.id, {}).items())
        next_hp, die_results = inspiration_rest.results(sheet, selected)
        if die_results:
            room.hit_points[sheet.tokenId] = next_hp
            if next_hp > sheet.hp.current and sheet.id in room.knockouts:
                from dnd_board.application.knockout import recover
                conditions = room.condition_overrides.get(sheet.id, sheet.conditions)
                room.condition_overrides[sheet.id] = recover(room, sheet.id, conditions)
                persist_sheet_conditions(room.id, sheet.id, room.condition_overrides[sheet.id])
        for result, (_, roll) in zip(die_results, selected, strict=True):
            resource = next(resource for resource in sheet.resources if resource.resource == result.resource)
            room.resource_uses.setdefault(sheet.tokenId, {})[resource.id] = result.remaining
            replacements = roll.dieReplacements or []
            note = "".join(f" (Heroic Inspiration: {r.original} → {r.replacement})" for r in replacements)
            await log_action_note(
                room, sheet, player, enum_label(rest_type),
                f"{resource.name}: {result.healing} healing, {result.hitPointsRestored} HP restored; {result.remaining} remaining{note}",
                result.die, list(result.rolls), action_operations(),
            )
    for prompt, summary in apply_rest_grants(room, pending_rest, party):
        source = next((sheet for sheet in party if sheet.id == prompt.sourceSheetId), None)
        if source is not None:
            if summary is None:
                summary = queue_excess(room, source, party)
            await log_action_note(room, source, player, prompt.label, summary, DiceType.D20, [], action_operations())
    # Rollback can replace the pending rest while an Inspiration callback holds its prior copy.
    if room.pending_rest and room.pending_rest.id == pending_rest.id:
        room.pending_rest = None
    commit_rest_time(room, player, pending_rest.timing)
    room.short_rests_taken = room.short_rests_taken + 1 if rest_type == RestType.SHORT_REST else 0
    record_event(room, player, "", "rest", enum_label(rest_type))
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    return sheet_state_message(room, player)


def add_npc(room: Room, board: Board, name: str, *, legacy_shop: bool = False) -> Token:
    token = Token(id=f"asset-{room.next_token_number}", kind=TokenKind.ASSET, owner="dm",
                  name=name, color=DEFAULT_TOKEN_COLOR, x=board.width / 2, y=board.height / 2,
                  radius=default_token_radius(board), inScene=not legacy_shop, tradeOpen=True if legacy_shop else None)
    room.next_token_number += 1
    room.tokens[token.id] = token
    return token


RATINGS = {"0", "1/8", "1/4", "1/2", *(str(i) for i in range(1, 31))}


def validated_rating(value: str | None) -> str | None:
    if value is not None and (not isinstance(value, str) or value not in RATINGS):
        raise ValueError("Invalid challenge rating")
    return value


class NpcRequest(BaseModel):
    name: str
    copyStatsFrom: str | None = None
    challengeRating: str | None = None


class InitiativeValues(BaseModel):
    modifier: StrictInt
    score: StrictInt


class NpcInitiativeSettings(BaseModel):
    npc: str
    initiative: InitiativeValues | None


@app.post("/api/rooms/{room_id}/npcs/initiative")
async def configure_npc_initiative(room_id: str, playerKey: str, settings: NpcInitiativeSettings):
    return await update_npc(room_id, playerKey, settings)


class TradeSettings(BaseModel):
    npc: str
    opened: StrictBool


@app.post("/api/rooms/{room_id}/npcs")
async def create_npc(room_id: str, playerKey: str, request: NpcRequest):
    return await update_npc(room_id, playerKey, request)


@app.post("/api/rooms/{room_id}/interactions/trade")
async def configure_trade(room_id: str, playerKey: str, settings: TradeSettings):
    return await update_npc(room_id, playerKey, settings)


async def update_npc(room_id: str, player_key: str, request: NpcRequest | TradeSettings | NpcInitiativeSettings):
    if player_key != "dm":
        raise HTTPException(403, "Only the DM can configure NPCs")
    room = get_or_create_room(sanitize_room_id(room_id))
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    staged = copy(room)
    staged.tokens = dict(room.tokens)
    staged.events = list(room.events)
    if isinstance(request, NpcRequest):
        name = request.name.strip()
        if not 1 <= len(name) <= 40:
            raise HTTPException(400, "Enter a name of up to 40 characters")
        npc = add_npc(staged, get_room_board(room), name)
        try:
            npc.challengeRating = validated_rating(request.challengeRating)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        if request.copyStatsFrom is not None:
            source = room.tokens.get(request.copyStatsFrom)
            if source is None or source.kind != TokenKind.ASSET:
                raise HTTPException(400, "Choose an existing NPC to copy base stats")
            if request.challengeRating is not None and request.challengeRating != source.challengeRating:
                raise HTTPException(400, "Copied NPCs inherit the original challenge rating")
            npc.npcStatSeed = source.npcStatSeed or source.id
            npc.challengeRating = source.challengeRating
            npc.printedInitiative = source.printedInitiative
        summary = f"{npc.name} joined the scene"
        kind = "npc"
    else:
        npc = copy(room.tokens.get(request.npc))
        if npc is None or npc.kind != TokenKind.ASSET:
            raise HTTPException(404, "NPC not found")
        if isinstance(request, NpcInitiativeSettings):
            values = request.initiative
            npc.printedInitiative = PrintedInitiative(values.modifier, values.score) if values else None
            label = f"{values.modifier:+d} ({values.score})" if values else "generated values"
            summary = f"{npc.name} · Initiative set to {label}"
            kind = "initiative"
        else:
            npc.tradeOpen = request.opened
            summary = f"{npc.name} · Trading {'open' if npc.tradeOpen else 'closed'}"
            kind = "trade"
        staged.tokens[npc.id] = npc
    player = Player("npc", "DM", "dm", None, room.id)
    record_event(staged, player, npc.id, kind, summary)
    try:
        save_room_to_disk(staged)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "NPC changes could not be saved") from exc
    room.tokens, room.events = staged.tokens, staged.events
    room.next_token_number = staged.next_token_number
    await broadcast_room_state(room)
    await broadcast_sheet_state(room)
    return {"id": npc.id, "summary": summary}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/inventory")
async def inventory_command(room_id: str, sheet_id: str, playerKey: str, command: inventory_service.Command):
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("inventory", "Inventory", normalize_player_key(playerKey, room.id), None, room.id)
    source = get_visible_sheet(room, player, sheet_id)
    if source is None or source.kind != TokenKind.CHARACTER:
        raise HTTPException(404, "Character not found")
    if not can_control_sheet_roll(player, source) or command.action in inventory_service.DM_ONLY and not is_dm(player):
        raise HTTPException(403, "Cannot perform this inventory action")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    if inventory_service.charged_use(source, command):
        return await activate_inventory(room.id, sheet_id=sheet_id, playerKey=playerKey, command=command)
    staged, summary = stage_inventory(room, player, source, command)
    record_event(staged, player, source.id, "inventory", summary)
    try:
        save_room_to_disk(staged)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Inventory changes could not be saved") from exc
    for field in ("party", "events", "death_saves", "equipment_slots", "encounter"):
        setattr(room, field, getattr(staged, field))
    await broadcast_sheet_state(room)
    return {"summary": summary}


def stage_inventory(room, player, source, command):
    target = get_visible_sheet(room, player, command.target) if command.target else None
    staged = copy(room)
    staged.party = deepcopy(room.party)
    staged.events = list(room.events)
    staged.death_saves = dict(room.death_saves)
    staged.equipment_slots = deepcopy(room.equipment_slots)
    members = {normalize_party_member_id(m.id, f"player-{i}"): m
               for i, m in enumerate(staged.party.members if staged.party else [], 1)}
    try:
        summary = inventory_service.apply(staged, command, source, target, members, all_room_sheets(room))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return staged, summary


def activation_plan(room, player, actor, command):
    if command.turnId != declarations.turn(room):
        raise HTTPException(409, "The turn changed")
    if not checkpoint_ready(room) or actor.kind != TokenKind.CHARACTER or not inventory_service.charged_use(actor, command):
        raise HTTPException(409, "Check the item and finish pending decisions")
    return stage_inventory(room, player, actor, command)


@gameplay_checkpoint
async def activate_inventory(room_id, sheet_id, playerKey, command):
    room, player, actor = roll_context(room_id, sheet_id, playerKey)
    staged, summary = activation_plan(room, player, actor, command)
    budget_changed = room.encounter != staged.encounter
    room.party, room.death_saves, room.encounter = staged.party, staged.death_saves, staged.encounter
    record_event(room, player, actor.id, "inventory", summary)
    if budget_changed:
        await after_checkpoint(broadcast_room_state)(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"summary": summary}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/equipment/{item_id}/slot")
async def update_sheet_equipment_slot(room_id: str, sheet_id: str, item_id: str, playerKey: str, slot: str) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-equipment", name="Sheet Equipment", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot update this sheet")

    item = next((candidate for candidate in sheet.equipment if sanitize_identifier(candidate.id) == sanitize_identifier(item_id)), None)
    if item is None:
        raise HTTPException(status_code=404, detail="Equipment item not found")

    equipment_slot = enum_value(EquipmentSlot, slot)
    if equipment_slot is None:
        raise HTTPException(status_code=400, detail="Invalid equipment slot")
    if item.scrap or equipment_slot not in valid_equipment_slots(item):
        raise HTTPException(status_code=400, detail="Invalid slot for equipment item")
    from dnd_board.rules.equipment import active_grip
    if equipment_slot in held_gear.HANDS and not active_grip(sheet):
        raise HTTPException(409, "The character cannot hold this item right now")

    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    staged = copy(room)
    staged.equipment_slots = deepcopy(room.equipment_slots)
    staged.ongoing_effects = dict(room.ongoing_effects)
    staged.events = list(room.events)
    staged.descents = dict(room.descents)
    staged.impacts = dict(room.impacts)
    set_equipment_slot(staged, sheet, item.id, equipment_slot)
    if equipment_slot != item.slot:
        from dnd_board.rules.descent import remove_worn
        remove_worn(staged, sheet.id, item.id)
        if sheet.id in staged.impacts and sheet.id not in room.impacts:
            pending = staged.impacts[sheet.id]
            record_event(staged, player, sheet.id, "movement",
                         f"{sheet.name} · {pending.remaining} ft remaining · confirm impact separately")
    if unarmed.free_hands(sheet, staged.equipment_slots[sheet.id]) < 0:
        if sheet.activeConcentration and sheet.activeConcentration.conjuredWeapon and sheet.activeConcentration.conjuredWeapon.present:
            raise HTTPException(409, "Release the conjured weapon before equipping this item")
        if sheet.grapples:
            raise HTTPException(409, "Release a grapple before equipping this item")
    record_event(staged, player, sheet.id, "equipment", f"{sheet.name} · {item.name} · {enum_label(equipment_slot)}")
    try:
        save_room_to_disk(staged)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Equipment changes could not be saved") from exc
    room.descents, room.impacts = staged.descents, staged.impacts
    room.equipment_slots = staged.equipment_slots
    room.ongoing_effects = staged.ongoing_effects
    room.events = staged.events
    await broadcast_room_state(room)
    await broadcast_sheet_state(room)
    updated = get_visible_sheet(room, player, sheet.id)
    return {"roomId": room.id, "sheet": project_sheet(updated) if updated else project_sheet(sheet)}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/ongoing-effects/remove")
async def remove_sheet_ongoing_effect(
    room_id: str,
    sheet_id: str,
    playerKey: str,
    resolutionSeed: int = Body(),
    effectNodePath: list[int] = Body(),
) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-ongoing-effect", name="Sheet Effect", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot update this sheet")
    if any(index < 0 for index in effectNodePath):
        raise HTTPException(status_code=400, detail="Invalid ongoing effect ID")

    effect_id = OngoingEffectId(resolutionSeed, EffectNodeId(tuple(effectNodePath)))
    active = next((effect for effect in sheet.ongoingEffects if effect.id == effect_id), None)
    if active is None:
        raise HTTPException(status_code=404, detail="Ongoing effect not found")
    if not remove_active_ongoing_effect(room, sheet, effect_id):
        raise HTTPException(status_code=400, detail="Ongoing effect cannot be removed manually")
    save_room_to_disk(room)
    await log_action_note(
        room,
        sheet,
        player,
        active.sourceLabel,
        "Ongoing effect removed",
        DiceType.D20,
        [],
        action_operations(),
    )
    await broadcast_room_state(room)
    updated = get_visible_sheet(room, player, sheet.id)
    return {"roomId": room.id, "sheet": project_sheet(updated) if updated else None}


@app.get("/api/rooms/{room_id}/events")
async def campaign_events(room_id: str, playerKey: str) -> list[CampaignEvent]:
    room = get_or_create_room(sanitize_room_id(room_id))
    return [e for e in room.events if not e.dmOnly or playerKey == "dm"]


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/stabilize")
@gameplay_checkpoint
async def stabilize_character(room_id: str, sheet_id: str, playerKey: str) -> dict[str, bool]:
    if playerKey != "dm":
        raise HTTPException(403, "Only the DM can confirm stabilization")
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-stabilize", "DM", "dm", None, room.id)
    sheet = get_visible_sheet(room, player, sheet_id)
    if sheet is None:
        raise HTTPException(404, "Sheet not found")
    if not checkpoint_ready(room) or not can_stabilize(sheet):
        raise HTTPException(409, "Stabilization is unavailable")
    state = room.death_saves.get(sheet_id)
    if state and state.stable:
        return {"stable": True}
    stabilize_sheet(room, sheet)
    record_event(room, player, sheet_id, "stabilized", f"{sheet.name} stabilized by DM")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"stable": True}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/hp")
async def correct_hp(room_id: str, sheet_id: str, playerKey: str, current: int = Body(embed=True, strict=True)) -> dict[str, Any]:
    if playerKey != "dm":
        raise HTTPException(403, "Only the DM can correct HP")
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("http-hp", "DM", "dm", None, room.id)
    sheet = get_visible_sheet(room, player, sheet_id)
    if sheet is None:
        raise HTTPException(404, "Sheet not found")
    if not 0 <= current <= sheet.hp.max:
        raise HTTPException(400, "HP outside sheet limits")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    if current != sheet.hp.current:
        previous = room.hit_points.get(sheet.tokenId)
        # Incapacitating a grappler also releases every target during save.
        previous_conditions = room.condition_overrides.copy()
        previous_grapples = room.grapples.copy()
        progress = room.death_saves.get(sheet.id)
        if current > 0 and progress:
            room.condition_overrides[sheet.id] = clear_death_saves(room, sheet.id, sheet.conditions)
        if current == 0 and sheet.kind == TokenKind.CHARACTER and ConditionType.DEAD not in sheet.conditions:
            room.death_saves[sheet.id] = DeathSaves(addedUnconscious=ConditionType.UNCONSCIOUS not in sheet.conditions)
            room.condition_overrides[sheet.id] = list(dict.fromkeys([*sheet.conditions, ConditionType.UNCONSCIOUS]))
        room.hit_points[sheet.tokenId] = current
        # A mark has no condition sources. Stage its removal with the reversible HP edit.
        previous_mark = room.active_concentrations.get(sheet.id)
        if current == 0 and previous_mark and (previous_mark.markedTargetId or previous_mark.ritualActionsLeft or previous_mark.timed):
            room.active_concentrations.pop(sheet.id)
        unlocked = [a for a in room.active_concentrations.values()
                    if current == 0 and a.markedTargetId == sheet.id and not a.canMoveMark]
        for mark in unlocked:
            mark.canMoveMark = True
        record_event(room, player, sheet.id, "hpCorrection", f"{sheet.name} · HP {sheet.hp.current} → {current}")
        try:
            save_room_to_disk(room)
        except (OSError, ValueError) as exc:
            room.events.pop()
            if previous_mark:
                room.active_concentrations[sheet.id] = previous_mark
            for mark in unlocked:
                mark.canMoveMark = False
            if progress:
                room.death_saves[sheet.id] = progress
            else:
                room.death_saves.pop(sheet.id, None)
            room.condition_overrides = previous_conditions
            room.grapples = previous_grapples
            if previous is None:
                room.hit_points.pop(sheet.tokenId)
            else:
                room.hit_points[sheet.tokenId] = previous
            raise HTTPException(503, "Could not save HP correction") from exc
        await broadcast_sheet_state(room)
    return {"current": current}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/conditions/{condition}")
@gameplay_checkpoint
async def update_sheet_condition(room_id: str, sheet_id: str, condition: str, playerKey: str, active: bool) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-condition", name="Sheet Condition", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot update this sheet")

    condition_type = enum_value(ConditionType, condition)
    if condition_type is None:
        raise HTTPException(status_code=400, detail="Invalid condition")
    if condition_type == ConditionType.UNCONSCIOUS and not active and sheet.id in room.death_saves:
        raise HTTPException(409, "Restore HP before clearing Unconscious")
    if condition_type == ConditionType.UNCONSCIOUS and sheet.naturalSleep and not active:
        raise HTTPException(409, "The DM must end natural sleep first")
    if (condition_type == ConditionType.PRONE and not active and ConditionType.UNCONSCIOUS in sheet.conditions
            and ConditionType.UNCONSCIOUS not in sheet.suppressedConditions):
        raise HTTPException(409, "An Unconscious creature remains Prone")
    from dnd_board.rules.shared.condition_effects import breaks_concentration
    if (condition_type in (ConditionType.DEAD, ConditionType.UNCONSCIOUS)
            or (active and sheet.id in room.active_concentrations and breaks_concentration([condition_type]))) and not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision before changing consciousness")
    if condition_type == ConditionType.EXHAUSTION:
        return await _update_exhaustion(room_id, sheet_id, playerKey, 1 if active else 0)

    if (condition_type == ConditionType.PRONE and not is_dm(player) and room.encounter
            and any(p.participantId == sheet.id for p in room.encounter.participantStates)):
        raise HTTPException(409, "Use Drop Prone or Stand Up on your turn, or ask the DM to correct Prone")
    from dnd_board.rules.descent import grant
    if not active and not is_dm(player) and movement.compelled_by(room, sheet.id, condition_type):
        raise HTTPException(409, "Ask the DM to resolve the end of compulsory movement")
    sources = room.timed_conditions.get(sheet.id, {}).get(condition_type, ())
    if not active and not is_dm(player) and any(s.castId for s in sources):
        raise HTTPException(409, "Ask the caster to dismiss the spell or the DM to correct it")
    protected = room.descents.get(sheet.id)
    if grant(condition_type) and (sheet.delayedImpact or (protected and protected.remaining)):
        if not is_dm(player) or not checkpoint_ready(room):
            raise HTTPException(409, "Finish pending decisions and ask the DM to correct a fall in progress")
    if (not active and protected and protected.condition == condition_type and not is_dm(player)
            and any(source.castId for source in protected.sources)):
        raise HTTPException(409, "Resolve the landing, dismiss the casting or ask the DM to correct protection")
    if condition_type == ConditionType.GRAPPLED and not active:
        arcane_hand.end_invalid_holds(room, sheet.id)
    updated_sheet_id = update_condition_state(
        room,
        sheet,
        condition_type,
        active,
        character_state_persistence(),
    )
    record_event(room, player, sheet.id, "condition", f'{sheet.name} · {enum_label(condition_type)} {"added" if active else "removed"}')
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    updated = get_visible_sheet(room, player, updated_sheet_id)
    return {"roomId": room.id, "sheet": project_sheet(updated) if updated else None}


def flask_inventory(room, actor):
    return member_inventory(room, actor.id)


def saved_member(room, sheet_id):
    return next((m for i, m in enumerate(room.party.members if room.party else [], 1)
                   if normalize_party_member_id(m.id, f"player-{i}") == sheet_id), None)


def member_inventory(room, sheet_id):
    member = saved_member(room, sheet_id)
    if not member or not member.sheet:
        raise HTTPException(404, "Choose a saved party member")
    return member.sheet


def flask_plan(room, player, actor, request, turn):
    target = get_visible_sheet(room, player, request.target)
    if not target:
        raise HTTPException(404, "Choose a saved party member and visible target")
    try:
        return target, flask.validate(room, actor, target, flask_inventory(room, actor), request, turn)
    except ActionServiceError as error:
        raise HTTPException(error.status_code, error.detail) from error


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/alchemists-fire")
@gameplay_checkpoint
async def throw_flask(room_id: str, sheet_id: str, playerKey: str, request: flask.Throw, turnId: str | None = None):
    return await throw_gear(room_id, sheet_id, playerKey, request, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/acid")
@gameplay_checkpoint
async def throw_acid(room_id: str, sheet_id: str, playerKey: str, request: flask.AcidThrow, turnId: str | None = None):
    return await throw_gear(room_id, sheet_id, playerKey, request, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/holy-water")
@gameplay_checkpoint
async def throw_holy_water(room_id: str, sheet_id: str, playerKey: str, request: flask.HolyWaterThrow, turnId: str | None = None):
    return await throw_gear(room_id, sheet_id, playerKey, request, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/oil")
@gameplay_checkpoint
async def throw_oil(room_id: str, sheet_id: str, playerKey: str, request: flask.OilThrow, turnId: str | None = None):
    return await throw_gear(room_id, sheet_id, playerKey, request, turnId)


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/tinderbox")
@gameplay_checkpoint
async def use_tinderbox(room_id: str, sheet_id: str, playerKey: str, request: tinderbox.Command, turnId: str | None = None):
    room, player, actor = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or room.pending_rest:
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(tinderbox.use(room, player, actor, request, turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/lighting")
@gameplay_checkpoint
async def change_light(room_id: str, sheet_id: str, playerKey: str, request: lighting.Command, turnId: str | None = None):
    room, player, actor = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room) or room.pending_rest:
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(lighting.change(
        room, player, actor, flask_inventory(room, actor), request, turnId, is_dm(player), action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/pour-oil")
@gameplay_checkpoint
async def pour_oil(room_id: str, sheet_id: str, playerKey: str, request: ground_oil.Pour, turnId: str | None = None):
    room, player, actor = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(ground_oil.pour(
        room, player, actor, flask_inventory(room, actor), request, turnId, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/ground-oil")
@gameplay_checkpoint
async def manage_oil(room_id: str, sheet_id: str, playerKey: str, request: ground_oil.Change, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm placement and ignition")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(ground_oil.change(room, player, sheet, request, turnId, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/dry-coating")
@gameplay_checkpoint
async def dry_coating(room_id: str, sheet_id: str, playerKey: str, revision: str):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm elapsed time")
    if not checkpoint_ready(room) or not sheet.coating or sheet.coating.revision != revision:
        raise HTTPException(409, "Check the current coating and pending choices")
    del room.coatings[sheet.id]
    record_event(room, player, sheet.id, "environment", f"{sheet.name} · {sheet.coating.label} dried")
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


async def throw_gear(room_id, sheet_id, playerKey, request, turnId):
    room, player, actor = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    target, label = flask_plan(room, player, actor, request, turnId)
    result = await action_service_response(flask.throw(
        room, player, actor, target, flask_inventory, request, turnId, label, action_operations(),
    ))
    if not is_dm(player) and any(k in result for k in ("saveChoice", "prompt", "inspiration")):
        return {"roomId": room.id}
    return result


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/burning")
@gameplay_checkpoint
async def update_burning(room_id: str, sheet_id: str, playerKey: str, active: bool, revision: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm ignition or dousing")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    try:
        burning.confirm(room, player, sheet, active, revision)
    except ActionServiceError as error:
        raise HTTPException(error.status_code, error.detail) from error
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/extinguish")
@gameplay_checkpoint
async def extinguish_self(room_id: str, sheet_id: str, playerKey: str, revision: str,
                          confirmed: bool, turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(burning.extinguish(
        room, player, sheet, revision, confirmed, turnId, action_operations(),
    ))


class IntakeReport(BaseModel):
    model_config = {"extra": "forbid", "allow_inf_nan": False, "strict": True}
    revision: str
    size: str
    food: float | None = None
    water: float | None = None
    provided: Literal["food", "water"] | None = None


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/supplies")
@gameplay_checkpoint
async def report_intake(room_id: str, sheet_id: str, playerKey: str, request: IntakeReport):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm daily intake")
    if (not checkpoint_ready(room) or room.encounter or room.proposals
            or room.rest_progress.stage or room.rest_progress.interruptions):
        raise HTTPException(409, "Finish the encounter, travel stage, rest or pending decision first")
    return await action_service_response(supplies.record(room, player, sheet, request, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/weather")
@gameplay_checkpoint
async def update_weather(room_id: str, sheet_id: str, playerKey: str, revision: str,
                         precipitation: Literal["rain", "snow", "clear"] | None = None,
                         wind: Literal["strong", "sandstorm", "calm"] | None = None,
                         fog: bool | None = None, aloft: bool | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm weather")
    if sheet.kind != TokenKind.CHARACTER:
        raise HTTPException(400, "Choose a party character")
    if not checkpoint_ready(room) or room.proposals:
        raise HTTPException(409, "Finish pending decisions and reviews first")
    current = sheet.weather or WeatherState()
    if revision != current.revision:
        raise HTTPException(409, "Check the current weather")
    try:
        state, change = weather.update(current, precipitation, wind, fog, aloft)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    label = f"{sheet.name} · {change}"
    if state.extinguishes:
        member = saved_member(room, sheet.id)
        equipment = member.sheet.equipment if member and member.sheet else None
        out = [item.name for item in equipment or [] if lighting.douse(item)]
        if room.burning.pop(sheet.id, None):
            out.append("Burning")
        if out:
            label += " · extinguished " + ", ".join(out)
    room.weather[sheet.id] = state
    record_event(room, player, sheet.id, "environment", label)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"outcome": label}


class ThinIceCommand(BaseModel):
    model_config = {"extra": "forbid", "strict": True, "allow_inf_nan": False}
    revision: str
    name: str = Field(max_length=64)
    action: Literal["create", "retire"]


class IceOccupant(BaseModel):
    model_config = {"extra": "forbid", "strict": True, "allow_inf_nan": False}
    id: str
    pounds: float = Field(ge=0, le=1e9)


class ThinIceLoad(BaseModel):
    model_config = {"extra": "forbid", "strict": True, "allow_inf_nan": False}
    revision: str
    name: str = Field(max_length=64)
    action: Literal["load"]
    occupants: list[IceOccupant]
    other: float = Field(ge=0, le=1e9)


@app.post("/api/rooms/{room_id}/thin-ice")
@gameplay_checkpoint
async def update_thin_ice(room_id: str, playerKey: str, request: ThinIceCommand | ThinIceLoad):
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player("thin-ice", "DM", normalize_player_key(playerKey, room.id), None, room.id)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can manage Thin Ice")
    if not checkpoint_ready(room) or room.proposals:
        raise HTTPException(409, "Finish pending decisions and reviews first")
    try:
        summary = thin_ice.update(room, player, all_room_sheets(room), request)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"summary": summary}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/ice")
@gameplay_checkpoint
async def update_ice(room_id: str, sheet_id: str, playerKey: str, present: bool, revision: str,
                     turnId: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can report displacement")
    if not checkpoint_ready(room) or room.proposals or turnId != declarations.turn(room):
        raise HTTPException(409, "Check the turn and pending decisions")
    return await action_service_response(ice.report(room, player, sheet, present, revision, action_operations()))


class TemperatureReport(BaseModel):
    model_config = {"extra": "forbid", "strict": True, "allow_inf_nan": False}
    revision: str
    minutes: int
    fahrenheit: float | None = None
    water: bool | None = None
    protection: str | None = None
    armor: bool | None = None


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/temperature")
@gameplay_checkpoint
async def update_temperature(room_id: str, sheet_id: str, playerKey: str, request: TemperatureReport):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can record temperature exposure")
    if not checkpoint_ready(room) or room.proposals:
        raise HTTPException(409, "Finish pending decisions and reviews first")
    try:
        interval = weather.plan(sheet, request)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return await action_service_response(exposure.temperature(room, player, sheet, interval, action_operations()))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/exposure")
@gameplay_checkpoint
async def update_exposure(room_id: str, sheet_id: str, playerKey: str, hazard: exposure.Hazard,
                          minutes: int, revision: str, depth: int | None = None, adapted: bool = False):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm water exposure")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    return await action_service_response(exposure.record(
        room, player, sheet, hazard, minutes, revision, depth, adapted, action_operations(),
    ))


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/breathing")
@gameplay_checkpoint
async def update_breathing(room_id: str, sheet_id: str, playerKey: str, action: breathing.Action,
                           revision: str | None = None, rounds: int = 1):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm breathing")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    try:
        breathing.change(room, player, sheet, action, revision, rounds, character_state_persistence())
    except ActionServiceError as error:
        raise HTTPException(error.status_code, error.detail) from error
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/footwear")
@gameplay_checkpoint
async def change_footwear(room_id: str, sheet_id: str, playerKey: str, revision: str, wearer: str | None = None):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can change the wearer")
    pair = room.footwear.get(sheet.id)
    stored = room.stowed_footwear.get(sheet.id, {})
    worn = pair and pair["revision"] == revision
    if not checkpoint_ready(room) or not (worn or revision in stored):
        raise HTTPException(409, "Check the footwear and pending decisions")
    name = pair["name"] if worn else stored[revision]
    subject = sheet.id
    outcome = "Modification removed"
    if wearer == utilize.STOWED:
        if not worn:
            raise HTTPException(409, "This pair is already unworn")
        utilize.put_away(room, sheet.id, name)
        outcome = "Taken off"
    elif wearer is not None:
        token = room.tokens.get(wearer)
        if not token or wearer in room.footwear:
            raise HTTPException(409, "Choose a wearer without modified footwear")
        room.footwear[wearer] = dict(name=name, revision=uuid4().hex)
        outcome = f"Now worn by {utilize.footwear_label(room, token)}"
        if not public_subject(room, wearer):
            subject = wearer
    if worn:
        del room.footwear[sheet.id]
    else:
        del stored[revision]
        if not stored:
            del room.stowed_footwear[sheet.id]
    label = f"{sheet.name} · {name} · {outcome}"
    record_event(room, player, subject, "footwear", label)
    return {"outcome": label}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/natural-sleep")
@gameplay_checkpoint
async def update_sleep(room_id: str, sheet_id: str, playerKey: str, active: bool):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm natural sleep")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    if sheet.kind != TokenKind.CHARACTER and sheet.tradeOpen is None:
        raise HTTPException(409, "Choose a character or NPC")
    try:
        label = sleep.change(room, sheet, active, character_state_persistence())
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    record_event(room, player, sheet.id, "condition", f"{sheet.name} · {label}")
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id, "sheet": project_sheet(get_visible_sheet(room, player, sheet.id))}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/voice-blocked")
@gameplay_checkpoint
async def update_voice(room_id: str, sheet_id: str, playerKey: str, active: bool):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm a voice restriction")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    if active == sheet.voiceBlocked:
        raise HTTPException(409, "Voice restriction already changed. Refresh the sheet")
    if active:
        room.voice_blocked[sheet.tokenId] = True
    else:
        room.voice_blocked.pop(sheet.tokenId, None)
    label = "Voice blocked · no Verbal components" if active else "Voice restriction removed"
    record_event(room, player, sheet.id, "environment", f"{sheet.name} · {label}")
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id, "voiceBlocked": active}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/underwater")
@gameplay_checkpoint
async def update_submersion(room_id: str, sheet_id: str, playerKey: str, active: bool):
    room, player, sheet = roll_context(room_id, sheet_id, playerKey)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can confirm submersion")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision first")
    if active == sheet.underwater:
        raise HTTPException(409, "Submersion already changed. Refresh the sheet")
    if active:
        room.underwater[sheet.tokenId] = True
    else:
        room.underwater.pop(sheet.tokenId, None)
    label = "Underwater · Fire resistance" if active else "Surfaced"
    if active and room.burning.pop(sheet.id, None):
        label += " · Fire extinguished"
    record_event(room, player, sheet.id, "environment", f"{sheet.name} · {label}")
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"roomId": room.id, "underwater": active}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/exhaustion")
@gameplay_checkpoint
async def update_sheet_exhaustion(room_id: str, sheet_id: str, playerKey: str, level: int) -> dict[str, Any]:
    return await _update_exhaustion(room_id, sheet_id, playerKey, level)


async def _update_exhaustion(room_id: str, sheet_id: str, playerKey: str, level: int) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-exhaustion", name="Sheet Exhaustion", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot update this sheet")

    if (intake := room.intake.get(sheet.id)) and level < intake.protected:
        raise HTTPException(409, "Confirm full food or water intake before removing those levels")
    if level >= 6 and not checkpoint_ready(room):
        raise HTTPException(409, "Finish the pending decision before applying lethal exhaustion")
    updated_sheet_id = update_exhaustion_state(
        room,
        sheet,
        level,
        character_state_persistence(),
    )
    updated = get_visible_sheet(room, player, updated_sheet_id)
    if updated is not None:
        room.hit_points[updated_sheet_id] = updated.hp.current
    record_event(room, player, sheet.id, "exhaustion", f'{sheet.name} · exhaustion {level}')
    save_room_to_disk(room)
    await after_checkpoint(broadcast_sheet_state)(room)
    updated = get_visible_sheet(room, player, updated_sheet_id)
    return {"roomId": room.id, "sheet": project_sheet(updated) if updated else None}


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/defenses/{defense}/{damage_type}")
async def update_sheet_damage_defense(room_id: str, sheet_id: str, defense: str, damage_type: str, playerKey: str, active: bool) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    sanitized_sheet_id = sanitize_identifier(sheet_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-defense", name="Sheet Defense", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    if not is_dm(player):
        raise HTTPException(status_code=403, detail="Only the DM can update damage defenses")

    sheet = get_visible_sheet(room, player, sanitized_sheet_id)
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")

    defense_type = enum_value(DamageDefenseType, defense)
    if defense_type is None:
        raise HTTPException(status_code=400, detail="Invalid damage defense")
    parsed_damage_type = enum_value(DamageType, damage_type)
    if parsed_damage_type is None:
        raise HTTPException(status_code=400, detail="Invalid damage type")

    updated_member = update_party_member_config(
        room.id,
        sanitized_sheet_id,
        lambda member: set_member_damage_defense(member, defense_type, parsed_damage_type, active),
    )

    updated_sheet_id = updated_member.id if updated_member is not None else sheet.tokenId
    if updated_member is None:
        set_room_damage_defense(room, updated_sheet_id, defense_type, parsed_damage_type, active)

    updated = get_visible_sheet(room, player, updated_sheet_id)
    record_event(room, player, sheet.id, "defense", f'{sheet.name} · {enum_label(parsed_damage_type)} {enum_label(defense_type)} {"added" if active else "removed"}')
    save_room_to_disk(room)
    return {"roomId": room.id, "sheet": project_sheet(updated) if updated else None}


@app.post("/api/rooms/{room_id}/rolls/{roll_id}/resolve")
@gameplay_checkpoint
async def resolve_roll(room_id: str, roll_id: str, playerKey: str, targetSheetId: str,
                       preserveRoll: bool = False, withinFiveFeet: bool | None = None,
                       defenderSeesAttacker: bool | None = None, targetSight: declarations.TargetSight | None = None,
                       cover: Cover | None = None, nearbyEnemy: str | None = None,
                       distanceFeet: int | None = None) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-roll-resolve", name="DM", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    if not is_dm(player):
        raise HTTPException(status_code=403, detail="Only the DM can resolve rolls")

    roll = next((candidate for candidate in room.pending_rolls.values() if candidate.id == sanitize_identifier(roll_id)), None)
    if roll is None:
        raise HTTPException(status_code=404, detail="Roll not found")

    target = get_visible_sheet(room, player, sanitize_identifier(targetSheetId))
    if target is None:
        raise HTTPException(status_code=404, detail="Target sheet not found")

    if cover_blocks(target, roll.sheetId, cover, area=roll.areaOrigin or bool(roll.areaStrike)):
        raise HTTPException(409, "Total Cover blocks this assignment. Check the effect origin.")
    roll = replace(roll, cover=cover)
    if preserveRoll and roll.singleAssignment:
        raise HTTPException(409, "Assign this roll once. Choose multiple recipients when declaring the spell.")
    if roll.areaStrike:
        event, targets = room.area_hits.get(roll.sheetId, (None, set()))
        if event != roll.id or target.id in targets or not checkpoint_ready(room):
            raise HTTPException(409, "Choose a new creature for the current strike after pending decisions")
        targets.add(target.id)

    reach = roll.reachFeet if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS else None
    if distanceFeet is not None and not reach:
        raise HTTPException(400, "Only melee weapon attacks and Unarmed Strikes use reach")
    if reach:
        try:
            withinFiveFeet = weapon_range.check_reach(reach, distanceFeet, withinFiveFeet)
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    if not roll.containsAttack and (targetSight is not None or defenderSeesAttacker is not None or nearbyEnemy is not None):
        raise HTTPException(400, "Sight rulings require an attack roll")
    if roll.containsAttack:
        from dnd_board.character_sheet import prone_for_attacks

        if nearbyEnemy is not None:
            try:
                withinFiveFeet, defenderSeesAttacker = nearby.confirm(
                    nearbyEnemy, roll.sheetId, target.id, all_room_sheets(room),
                    withinFiveFeet, defenderSeesAttacker, targetSight)
            except ActionServiceError as error:
                raise HTTPException(error.status_code, error.detail) from error
        # A preserved card can be applied to another target at a different distance.
        if withinFiveFeet is None and prone_for_attacks(target):
            raise HTTPException(409, "Confirm whether the attacker is within 5 feet of the Prone target")
        if target.dodging and defenderSeesAttacker is None:
            raise HTTPException(409, "Confirm whether the dodging defender can see the attacker")
        roll = replace(roll, nearbyEnemy=nearbyEnemy is not None, withinFiveFeet=bool(withinFiveFeet),
                       defenderSeesAttacker=defenderSeesAttacker, targetSight=targetSight)
    try:
        return await resolve_pending_roll(room, roll, target, preserveRoll, resolution_operations())
    except ResolutionServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error


@app.post("/api/rooms/{room_id}/sheet/{sheet_id}/inspiration-award")
async def award_inspiration(room_id: str, sheet_id: str, playerKey: str) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player(id="http-award", name="DM", player_key=normalize_player_key(playerKey, room.id),
                    websocket=None, room_id=room.id)
    if not is_dm(player):
        raise HTTPException(403, "Only the DM can award Heroic Inspiration")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish the current decision first")
    sheets = all_room_sheets(room)
    sheet = next((s for s in sheets if s.id == sheet_id and s.kind == TokenKind.CHARACTER), None)
    if sheet is None:
        raise HTTPException(404, "Party member not found")
    if available(room, sheet):
        summary = queue_excess(room, sheet, sheets)
    else:
        give_inspiration(room, sheet)
        summary = f"DM awarded Heroic Inspiration to {sheet.name}"
    record_event(room, player, sheet.id, "resource", summary)
    save_room_to_disk(room)
    await broadcast_sheet_state(room)
    return sheet_state_message(room, player)


class InspirationAwardResponse(BaseModel):
    targetSheetId: str | None


@app.post("/api/rooms/{room_id}/inspiration-awards/{decision_id}")
@gameplay_checkpoint
async def respond_to_award(
    room_id: str, decision_id: str, playerKey: str, response: InspirationAwardResponse,
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    player = Player(id="http-award", name="Inspiration", player_key=normalize_player_key(playerKey, room.id),
                    websocket=None, room_id=room.id)
    sheets = all_room_sheets(room)
    award = room.inspiration_awards.get(decision_id)
    source = next((s for s in sheets if award and s.id == award.sheet_id), None)
    if source is None:
        raise HTTPException(404, "Award expired")
    if not can_control_sheet_roll(player, source):
        raise HTTPException(403, "Only the recipient or DM can pass on an award")
    summary = f"{source.name} declined to pass on excess Heroic Inspiration"
    if award.turn_feature:
        if response.targetSheetId not in (None, source.id):
            raise HTTPException(409, "This start-of-turn grant is for the active character only")
        summary = f"{source.name} declined {award.turn_feature}"
        if response.targetSheetId:
            give_inspiration(room, source)
            summary = f"{source.name} gained Heroic Inspiration from {award.turn_feature}"
    elif response.targetSheetId is not None:
        eligible = award_targets(room, sheets)
        target = next((s for s in eligible if s.id == response.targetSheetId), None)
        if target is None:
            raise HTTPException(409, "Choose a party member without Heroic Inspiration")
        give_inspiration(room, target)
        summary = f"{source.name} passed excess Heroic Inspiration to {target.name}"
        if len(eligible) == 1:
            room.inspiration_awards.clear()
    room.inspiration_awards.pop(decision_id, None)
    record_event(room, player, source.id, "resource", summary)
    if award.turn_feature:
        await resume_turn_transition(room, all_room_sheets(room), encounter_operations())
    save_room_to_disk(room)
    return sheet_state_message(room, player)


@app.post("/api/rooms/{room_id}/inspiration/{decision_id}")
@gameplay_checkpoint
async def respond_to_inspiration(
    room_id: str, decision_id: str, playerKey: str, dieIndex: list[int] | None = Query(None),
) -> dict[str, Any]:
    room = get_or_create_room(sanitize_room_id(room_id))
    pending = room.pending_inspiration
    if pending is None or pending.id != decision_id:
        raise HTTPException(404, "Inspiration choice expired")
    key = normalize_player_key(playerKey, room.id)
    if key not in ("dm", pending.sheet.owner):
        raise HTTPException(403, "Cannot choose another player's die")
    if dieIndex and (len(dieIndex) != 1 or not 0 <= dieIndex[0] < len(pending.public()["dice"])):
        raise HTTPException(400, "Choose one rolled die or keep the roll")
    sheet = next((s for s in all_room_sheets(room) if s.id == pending.sheet.id), None)
    if sheet is None or (dieIndex and not available(room, sheet)):
        raise HTTPException(409, "Heroic Inspiration is unavailable")
    try:
        result = await finish_inspiration(room, pending, sheet, dieIndex[0] if dieIndex else None)
        if (room.encounter and room.encounter.status == EncounterStatus.TRANSITIONING
                and not room.pending_inspiration and not room.pending_resolution_prompts):
            await resume_turn_transition(room, all_room_sheets(room), encounter_operations())
        if key != "dm" and (private_result(room, result) or "initiatives" in result or result.get("type") == "sheet_state"
                            or "saveChoice" in result or "inspiration" in result or "prompt" in result):
            return sheet_state_message(room, Player("choice", key, key, None, room.id))
        return result
    except (ActionServiceError, ResolutionServiceError) as error:
        raise HTTPException(error.status_code, error.detail) from error


@app.post("/api/rooms/{room_id}/resolution-prompts/{prompt_id}/respond")
@gameplay_checkpoint
async def respond_to_resolution_prompt(room_id: str, prompt_id: str, playerKey: str, use: bool | None = None, choice: str | None = None) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-resolution-prompt", name="Prompt", player_key=normalize_player_key(playerKey, room.id), websocket=None, room_id=room.id)
    prompt = room.pending_resolution_prompts.get(sanitize_identifier(prompt_id))
    if prompt is None:
        raise HTTPException(status_code=404, detail="Resolution prompt not found")
    if not is_dm(player) and prompt.ownerPlayerKey != player.player_key:
        raise HTTPException(status_code=403, detail="Cannot answer another player's prompt")
    if prompt.choiceOptions is None and use is None:
        raise HTTPException(status_code=400, detail="Specify whether to use the interaction")

    target = get_visible_sheet(room, Player(id="prompt-dm", name="DM", player_key="dm", websocket=None, room_id=room.id), prompt.targetSheetId)
    if target is None:
        raise HTTPException(status_code=404, detail="Target sheet not found")

    try:
        result = await respond_to_prompt(room, prompt, player, target, bool(use), resolution_operations(), choice=choice)
        if not room.pending_inspiration and room.encounter is not None and room.encounter.status == EncounterStatus.TRANSITIONING:
            await resume_turn_transition(
                room,
                visible_sheets(room, Player("encounter-dm", "DM", "dm", None, room.id)),
                encounter_operations(),
            )
        other_prompt = "prompt" in result and result["prompt"]["ownerPlayerKey"] != player.player_key
        if not is_dm(player) and (private_result(room, result) or other_prompt or "saveChoice" in result or "inspiration" in result):
            return sheet_state_message(room, player)
        return result
    except (ActionServiceError, ResolutionServiceError) as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error


@app.get("/campaigns/{campaign_id}/{asset_kind}/{filename}")
async def serve_campaign_asset(campaign_id: str, asset_kind: str, filename: str) -> FileResponse:
    campaign = get_campaign(sanitize_identifier(campaign_id))
    if campaign is None or asset_kind not in {"boards", "party"}:
        raise HTTPException(status_code=404, detail="Asset not found")

    target = campaign.path / asset_kind / Path(filename).name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(target)


@app.post("/api/rooms/{room_id}/load")
async def load_room(room_id: str, playerKey: str) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    if normalize_player_key(playerKey, sanitized_room_id) != "dm":
        raise HTTPException(status_code=403, detail="Only the DM can load room state")

    room = get_or_create_room(sanitized_room_id)
    loaded = await load_room_from_disk(room, Player(id="http-load", name="DM", player_key="dm", websocket=None))
    if not loaded:
        raise HTTPException(status_code=404, detail="No saved room state found")

    return {
        "roomId": room.id,
        "loaded": True,
        "tokens": [token_to_dict(token) for token in room.tokens.values()],
        "fog": fog_to_dict(room.fog),
        "board": board_to_dict(get_room_board(room)),
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    global next_connection_id
    await websocket.accept()
    player = Player(id=f"connection-{next_connection_id}", name="Player", player_key="", websocket=websocket)
    next_connection_id += 1
    try:
        await send(player, {"type": "hello", "playerId": player.id})
        # A rejected join or a disconnected broadcast can close the socket inside handle_message.
        while websocket.application_state == WebSocketState.CONNECTED:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                continue

            await handle_message(player, message)
    except WebSocketDisconnect:
        pass
    finally:
        await leave_room(player)


async def handle_message(player: Player, message: dict[str, Any]) -> None:
    message_type = message.get("type")

    if message_type == "join_room":
        await join_room(
            player,
            str(message.get("roomId", "table")),
            str(message.get("playerName", "Player")),
            str(message.get("playerKey", "")),
        )
        # Cover changes made between the initial HTTP snapshot and joining.
        if message.get("includeSheets") is True and (room := get_player_room(player)):
            await send(player, sheet_state_message(room, player))
        return

    room = get_player_room(player)
    if room is None:
        return

    if message_type == "request_token_lock":
        await lock_token(room, player, str(message.get("tokenId", "")), message)
        return

    if message_type == "move_token":
        await move_token(room, player, str(message.get("tokenId", "")), message)
        return

    if message_type == "release_token":
        await release_token(room, player, str(message.get("tokenId", "")))
        return

    if message_type == "set_token_scene":
        await set_token_scene(room, player, str(message.get("tokenId", "")), message)
        return

    if message_type == "set_token_radius":
        await set_token_radius(room, player, str(message.get("tokenId", "")), message.get("radius"))
        return

    if message_type == "set_fog_mode":
        await set_fog_mode(room, player, message)
        return

    if message_type == "reveal_fog":
        await reveal_fog(room, player, message)
        return

    if message_type == "set_board":
        await set_board(room, player, str(message.get("boardId", "")))
        return

    if message_type == "load_asset":
        await load_asset_token(room, player, str(message.get("assetKind", "")), str(message.get("assetId", "")))
        return

    if message_type in {"delete_token", "clear_scene"} and (
        not checkpoint_ready(room) or room.rest_progress.marchSaves or room.protection_choice
        or room.retry_decision or room.casting_notifications is not None
    ):
        if message_type == "delete_token" and is_dm(player):
            await send(player, {"type": "token_delete_failed", "reason": "Finish the pending decision before deleting a token."})
        return

    if message_type == "delete_token":
        await delete_token(room, player, str(message.get("tokenId", "")))
        return

    if message_type == "clear_scene":
        await clear_scene(room, player)


async def join_room(player: Player, requested_room_id: str, player_name: str, player_key: str) -> None:
    await leave_room(player)

    room_id = sanitize_room_id(requested_room_id)
    room = get_or_create_room(room_id)

    if len(room.players) >= MAX_PLAYERS:
        if player.websocket is not None:
            await player.websocket.close(code=1008, reason="Room is full")
        return

    player.room_id = room_id
    player.player_key = normalize_player_key(player_key, room_id)
    player.name = player_name.strip()[:24] or "Player"
    room.players[player.id] = player

    await broadcast_room_state(room)


async def leave_room(player: Player) -> None:
    if player.room_id is None:
        return

    room = rooms.get(player.room_id)
    player.room_id = None
    if room is None:
        return

    room.players.pop(player.id, None)
    for token in room.tokens.values():
        if token.lockedBy == player.player_key:
            token.lockedBy = None
            save_room_to_disk(room)
            await broadcast(room, {"type": "token_updated", "token": token_to_dict(token)})

    await broadcast(room, {"type": "player_count", "count": len(room.players)})

    if not room.players:
        rooms.pop(room.id, None)


async def lock_token(room: Room, player: Player, token_id: str, message: dict[str, Any] | None = None) -> None:
    await apply_token_lock(room, player, token_id, message, board_operations())


async def move_token(room: Room, player: Player, token_id: str, message: dict[str, Any]) -> None:
    await apply_token_move(room, player, token_id, message, board_operations())


async def release_token(room: Room, player: Player, token_id: str) -> None:
    await apply_token_release(room, player, token_id, board_operations())


async def set_token_scene(room: Room, player: Player, token_id: str, message: dict[str, Any]) -> None:
    await apply_token_scene(room, player, token_id, message, board_operations())


async def set_token_radius(room: Room, player: Player, token_id: str, radius: Any) -> Token | None:
    return await apply_token_radius(room, player, token_id, radius, board_operations())


def apply_token_radius_from_message(room: Room, player: Player, token: Token, message: dict[str, Any]) -> None:
    apply_radius_from_message(room, player, token, message, board_operations())


async def set_fog_mode(room: Room, player: Player, message: dict[str, Any]) -> None:
    await apply_fog_mode(room, player, message, board_operations())


async def reveal_fog(room: Room, player: Player, message: dict[str, Any]) -> None:
    await apply_fog_reveal(room, player, message, board_operations())


def is_redundant_reveal_area(revealed_areas: list[RevealedArea], area: RevealedArea) -> bool:
    return reveal_is_redundant(revealed_areas, area, board_operations())


async def set_board(room: Room, player: Player, board_id: str) -> None:
    await apply_board_selection(room, player, board_id, board_operations())


async def load_asset_token(room: Room, player: Player, asset_kind: str, asset_id: str) -> None:
    await apply_asset_load(room, player, asset_kind, asset_id, board_operations())


async def delete_token(room: Room, player: Player, token_id: str) -> None:
    await apply_token_deletion(room, player, token_id, board_operations())


async def clear_scene(room: Room, player: Player) -> None:
    await apply_scene_clear(room, player, board_operations())


def get_or_create_room(room_id: str) -> Room:
    room = rooms.get(room_id)
    if room is not None:
        return room

    path = existing_save_path(room_id)
    saved = read_room_save(path)
    if saved is None and path.exists():
        raise ValueError(f"Unreadable campaign save: {path.name}")
    room = build_room(room_id, saved)
    rooms[room_id] = room
    return room


def build_room(room_id: str, saved: LoadedRoomSave | None) -> Room:
    party = saved.party if saved and saved.party is not None else load_party_manifest_config(
        campaign_asset_dir("party", room_id) / "party.json"
    )
    saved_board_id = valid_saved_board_id(saved, room_id)
    saved_board = get_board(saved_board_id, room_id) or fallback_board()
    saved_tokens = saved_tokens_from_data(saved, saved_board, room_id)
    if saved is not None and saved_tokens is None:
        raise ValueError("Invalid token data in campaign save")
    tokens = merge_saved_tokens_with_party(saved_tokens or [], room_id, party)
    runtime = saved.runtime if saved else CampaignRuntime()
    room = Room(
        **{f.name: getattr(runtime, f.name) for f in fields(CampaignRuntime)},
        id=room_id,
        party=party,
        tokens={token.id: token for token in tokens},
        players={},
        fog=saved_fog_from_data(saved, saved_board),
        board_id=saved_board_id,
        pending_rolls={},
        pending_resolution_prompts={},
        roll_history=[],
        max_hit_point_increases=saved.max_hit_point_increases if saved else {},
        max_hit_point_reductions=saved.max_hit_point_reductions if saved else {},
        exhaustion_levels=saved.exhaustion_levels if saved else {},
        suppressed_conditions=saved.suppressed_conditions if saved else {},
        active_concentrations=saved.active_concentrations if saved else {},
        resource_uses=saved.resource_uses if saved else {},
        ongoing_effects=saved.ongoing_effects if saved else {},
        scheduled_effects=saved.scheduled_effects if saved else {},
        pending_effect_executions={},
    )
    from dnd_board.rules.descent import reconcile_worn
    from dnd_board.rules.timed_spells import sync
    for actor, conditions in room.condition_overrides.items():
        sync(room, actor, conditions)
    for index, member in enumerate(party.members if party else [], 1):
        actor = normalize_party_member_id(member.id, f"player-{index}")
        reconcile_worn(room, actor, member.sheet.equipment or [] if member.sheet else [])
        if actor not in room.condition_overrides and member.sheet:
            sync(room, actor, member.sheet.conditions or [])
    room.next_token_number = max(next_dynamic_token_number(tokens), room.next_token_number)
    # Upgrade the former room-wide shop once, leaving closed campaigns untouched.
    if room.merchant_open:
        add_npc(room, saved_board, "Merchant", legacy_shop=True)
        room.merchant_open = False
    sleep.reconcile(room, normalize_party_member_id)
    reconcile_concentration(room)
    held_gear.release(room, normalize_party_member_id)
    return room


def reconcile_concentration(room: Room) -> None:
    """Repair stale saves in the restored room without writing into a live campaign."""
    from dnd_board.rules.shared.condition_effects import breaks_concentration

    if not room.active_concentrations:
        return
    members = {normalize_party_member_id(m.id, f"player-{i}"): m
               for i, m in enumerate(room.party.members if room.party else [], 1)}

    def authored(key, campaign):
        member = members.get(key)
        return (member.sheet.conditions or []) if member and member.sheet else []

    def persist(campaign, key, conditions):
        if key in members:
            set_member_conditions(members[key], conditions)

    local = replace(character_state_persistence(), save_room=lambda _: None,
                    load_conditions=authored, persist_conditions=persist)
    broken = []
    for key in room.active_concentrations:
        member = members.get(key)
        immune = list(member.sheet.conditionImmunities or []) if member and member.sheet else []
        immune.extend(g.immunity for g in protections.applicable(room, key).values())
        conditions = room.condition_overrides.get(key, authored(key, room.id))
        if breaks_concentration(conditions, room.suppressed_conditions.get(key, []), immune):
            broken.append(key)
    for key in broken:
        clear_active_concentration(room, key, local)


def seed_tokens(campaign_id: str | None = None) -> list[Token]:
    return [party_member_to_token(member, index) for index, member in enumerate(load_party_members(campaign_id))]


def party_member_to_token(member: PartyMember, index: int) -> Token:
    return Token(
        id=member.id,
        kind=TokenKind.CHARACTER,
        name=member.name,
        owner=member.owner,
        color=DEFAULT_TOKEN_COLOR,
        x=240 + index * 80,
        y=260 + (index % 2) * 80,
        radius=DEFAULT_TOKEN_RADIUS,
        inScene=False,
        avatarUrl=member.avatarUrl,
    )


def merge_saved_tokens_with_party(saved_tokens: list[Token], campaign_id: str | None = None, party: PartyManifest | None = None) -> list[Token]:
    saved_by_id = {token.id: token for token in saved_tokens}
    tokens: list[Token] = []
    members = members_from_config(party, campaign_id) if party and party.members else load_party_members(campaign_id)
    for index, member in enumerate(members[:MAX_PLAYERS]):
        token = party_member_to_token(member, index)
        saved = saved_by_id.get(token.id)
        if saved is not None and saved.kind == TokenKind.CHARACTER:
            token.x = saved.x
            token.y = saved.y
            token.radius = saved.radius
            token.inScene = saved.inScene
            token.armorPreference = saved.armorPreference
        tokens.append(token)

    tokens.extend(token for token in saved_tokens if token.kind != TokenKind.CHARACTER)
    return tokens


def get_player_room(player: Player) -> Room | None:
    if player.room_id is None:
        return None
    return rooms.get(player.room_id)


def get_room_board(room: Room) -> Board:
    return get_board(room.board_id, room.id) or fallback_board()


def max_token_radius(board: Board) -> float:
    return board_max_token_radius(board, board_operations())


def default_token_radius(board: Board) -> float:
    return board_default_token_radius(board, board_operations())


async def broadcast_room_state(room: Room) -> None:
    await broadcast(room, room_state_message(room))


async def broadcast_rest_prompts(room: Room) -> None:
    disconnected: list[Player] = []
    for participant in list(room.players.values()):
        try:
            await send(participant, {
                "type": "rest_prompts_updated",
                "prompts": [serialize_dataclass(prompt) for prompt in visible_rest_prompts(room.pending_rest, participant.player_key, is_dm(participant))],
            })
        except (RuntimeError, WebSocketDisconnect):
            disconnected.append(participant)
    for participant in disconnected:
        await leave_room(participant)


async def broadcast_sheet_state(room: Room) -> None:
    disconnected: list[Player] = []
    for participant in list(room.players.values()):
        try:
            await send(participant, sheet_state_message(room, participant))
        except (RuntimeError, WebSocketDisconnect):
            disconnected.append(participant)
    for participant in disconnected:
        await leave_room(participant)


def room_state_message(room: Room) -> dict[str, Any]:
    return {
        "type": "room_state",
        "roomId": room.id,
        "players": [{"id": player.id, "name": player.name} for player in room.players.values()],
        "tokens": [token_to_dict(token) for token in room.tokens.values()],
        "fog": fog_to_dict(room.fog),
        "board": board_to_dict(get_room_board(room)),
        "boards": [board_to_dict(board) for board in list_boards(room.id)],
        "assets": [asset_to_dict(asset) for asset in list_assets()],
        "encounter": encounter_to_dict(room.encounter),
    }



# Registered endpoints remain the single implementation of their gameplay rules.
# FastAPI has parsed their arguments before the checkpoint sees a proposal.
GEAR_THROWS = {throw_oil: Kind.OIL, throw_flask: Kind.FLASK, throw_acid: Kind.ACID, throw_holy_water: Kind.HOLY_WATER}
ACTION_KINDS = {
    **GEAR_THROWS,
    update_load: Kind.MOVEMENT,
    activate_inventory: Kind.INVENTORY,
    pour_oil: Kind.POUR,
    change_light: Kind.LIGHTING,
    use_tinderbox: Kind.TINDERBOX,
    roll_sheet_attack: Kind.ATTACK, roll_sheet_damage: Kind.DAMAGE,
    roll_sheet_spell_attack: Kind.SPELL_ATTACK, roll_sheet_bound_weapon_attack: Kind.SPELL_ATTACK,
    roll_sheet_spell_damage: Kind.SPELL, roll_sheet_spell_healing: Kind.SPELL,
    roll_sheet_spell_temporary_hit_points: Kind.SPELL, roll_sheet_spell_effect: Kind.SPELL,
    roll_sheet_ability_check: Kind.CHECK, roll_sheet_saving_throw: Kind.SAVE,
    roll_sheet_resource_action: Kind.FEATURE, roll_sheet_ability_action: Kind.FEATURE,
    cast_table_spell: Kind.TABLE, change_area: Kind.AREA, change_conjured_weapon: Kind.CONJURED, change_repeated_attack: Kind.REPEAT, cast_protection: Kind.PROTECTION,
    cast_volley: Kind.VOLLEY, update_mark: Kind.MARK, hold_spell: Kind.READY, ready_action: Kind.READY,
    improvise: Kind.IMPROVISED, take_hide: Kind.HIDE, take_influence: Kind.INFLUENCE,
    extinguish_self: Kind.EXTINGUISH, ride_mount: Kind.RIDE, give_first_aid: Kind.FIRST_AID, take_help: Kind.HELP, resolve_fall: Kind.MOVEMENT, travel: Kind.MOVEMENT, take_step_wind: Kind.MOVEMENT, take_patient_defense: Kind.MOVEMENT, take_movement_action: Kind.MOVEMENT, take_dodge: Kind.DODGE, change_weapon_bond: Kind.BOND,
    exchange_resource: Kind.EXCHANGE, unarmed_action: Kind.UNARMED,
}


def action_kind(handler, args):
    if handler is take_step_wind and args["request"].passenger is not None:
        return Kind.TRANSPORT
    # Ending an effect or answering a reaction never opens another approval window.
    if ((handler is change_repeated_attack and args["action"] == repeated_attacks.Action.RELEASE)
            or (handler is change_conjured_weapon and args["action"] == conjured_weapons.Action.RELEASE)
            or (handler is use_tinderbox and args["request"].fire == tinderbox.Fire.STOP)
            or (handler in GEAR_THROWS and args["request"].readied is not None)
            or isinstance(args.get("request"), ready.Respond)
            or (handler is unarmed_action and args["request"].action == unarmed.Action.RELEASE) or args.get("action") in ("end", "separated")
            or (handler is cast_table_spell and args.get("key") == "stop")):
        return None
    if handler is roll_sheet_ability_check and args.get("task") is not None:
        tool = utilize.sample_tool(args.get("tool"))
        if tool:
            return Kind.ALCHEMY if tool == utilize.ToolType.ALCHEMISTS_SUPPLIES else Kind.SAMPLE
    return ACTION_KINDS.get(handler)


def equipment_bonus(actor, ability, skills, map_item, wayfinding, crowbar, leverage):
    try:
        return check_equipment.bonus(actor, ability, skills, map_item, wayfinding, crowbar, leverage)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


async def prepare_action(room, handler, kind, args, approved):
    if handler is roll_sheet_ability_check and (task_name := args.get("travelTask")):
        stage = room.rest_progress.stage
        if (not stage or room.rest_progress.revision != args.get("revision")
                or sanitize_identifier(args["sheet_id"]) not in stage.participants):
            raise HTTPException(409, "Check the current stage and travelers")
        dc = journey.TERRAIN[stage.terrain].checks()[task_name]
        skill = "perception" if task_name == "Search" else "survival"
        if (args.get("ability") != "wisdom" or args.get("skill") != [skill] or args.get("task") is not None
                or args.get("difficultyClass") not in (None, dc)
                or (task_name != "Navigate" and (args.get("wayfinding") or args.get("mapItem") is not None))):
            raise HTTPException(400, "Check the travel task, skill and terrain DC")
        args["difficultyClass"] = dc
    if handler is roll_sheet_ability_check:
        senses = check_senses(**args)
    if handler is roll_sheet_ability_check and args.get("lightlyObscured"):
        if args.get("skill") != ["perception"] or args.get("ability") != "wisdom":
            raise HTTPException(400, "Select Wisdom (Perception) for a Lightly Obscured sight check")
    if handler is roll_sheet_ability_check and args.get("task") is None:
        skills, tools = args.get("skill") or [], args.get("tool") or []
        if len(skills) > 1 or len(tools) > 1:
            raise HTTPException(400, "Choose at most one skill and one tool")
        try:
            _, selected_skill, _ = validate_ability_roll(
                args["ability"], skills[0] if skills else None, tools[0] if tools else None, args.get("difficultyClass"),
            )
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        if (args.get("bonus") or args.get("confirmed") or args.get("qualified")
                or (args.get("revision") is not None and not args.get("travelTask"))
                or any(args.get(key) is not None for key in ("detail", "wearer", "item", "subject", "patch"))):
            raise HTTPException(400, "Select a listed task")
    raw = args.get("targets") if "intent" in args else None
    weapon_attack = handler in (roll_sheet_attack, roll_sheet_bound_weapon_attack, roll_sheet_ability_action)
    # Keep untargeted draggable rolls available. A declared trigger always binds recipients.
    group_request = args.get("triggerId") is not None or (handler is roll_sheet_spell_effect and args.get("confirmed"))
    if args.get("reviewSight") and not raw:
        raise HTTPException(400, "Choose an attack target for sight review")
    if not group_request and args.get("flurryStrike") is None and args.get("distanceFeet") is None and kind not in (Kind.REPEAT, Kind.INFLUENCE, Kind.IMPROVISED) and not approved and not raw and (args["playerKey"] == "dm" or room.action_policy == ActionPolicy.AUTOMATIC):
        return None, None
    _, player, actor = roll_context(room.id, args["sheet_id"], args["playerKey"])
    declarations.check_cast(kind, actor, args)
    if handler is roll_sheet_ability_check and args.get("task") is None:
        try:
            validate_perception(actor, selected_skill, senses)
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    if handler in (travel, take_movement_action, take_dodge):
        actor = directed_sheet(room, player, actor, args["directMount"], args["turnId"], args.get("bonus"))
    if handler is roll_sheet_ability_check and args.get("task") is not None:
        try:
            label = utilize.proposal(utilize.plan(room, actor, senses=senses, **args))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is take_step_wind:
        try:
            label, _, _ = step_wind.plan(room, actor, args["turnId"], args["request"], visible_sheets(room, player))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is take_patient_defense:
        try:
            label = patient_defense.plan(actor, args["focused"]).label
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is activate_inventory:
        _, label = activation_plan(room, player, actor, args["command"])
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is use_tinderbox:
        try:
            label = tinderbox.plan(room, actor, args["request"], args["turnId"])
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is change_light:
        try:
            label = lighting.plan(room, actor, flask_inventory(room, actor), args["request"], args["turnId"], is_dm(player))[-1]
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is pour_oil:
        try:
            label = ground_oil.plan(room, actor, flask_inventory(room, actor), args["request"], args["turnId"])[0]
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler in GEAR_THROWS:
        _, label = flask_plan(room, player, actor, args["request"], args["turnId"])
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is extinguish_self:
        try:
            label = burning.proposal(room, actor, args["revision"], args["confirmed"], args["turnId"])
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is ride_mount:
        try:
            label, _ = riding.plan(room, player, actor, args["turnId"], args["request"], visible_sheets(room, player))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is update_load:
        _, label = load_plan(room, actor, args["request"], args["turnId"])
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is resolve_fall:
        if args["turnId"] != declarations.turn(room):
            raise HTTPException(409, "Check the current turn")
        try:
            label = falling.plan(actor, args["feet"], args["entry"], args["flying"], args["hover"], room.encounter,
                                 args["impactId"], is_dm(player))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif handler is travel:
        try:
            label, _ = movement.plan(room, player, actor, args["turnId"], args["step"], args["spent"],
                                     args["feet"], args["mode"], args["difficult"], args["drag"], args["checkOnly"],
                                     movement.Jump(args["approach"], args["dexterity"], args["landing"],
                                                   args["vault"], args["heightInches"], jump_source(args.get("jumpSource"))),
                                     movement.Space(args["moverSize"], args["occupantSize"], args["passage"],
                                                    args["stopOccupied"]), args["slippery"],
                                     travel_transport(room, player, actor, args.get("holds")),
                                     movement.SurfaceStop(args["surfaceEnd"], args["fallFeet"], args["fallEntry"]))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif kind == Kind.UNARMED and args["request"].action in unarmed.STRIKES:
        request = args["request"]
        candidates = {s.id: s for s in visible_sheets(room, player) if s.id != actor.id and public_subject(room, s.id)}
        target = candidates.get(sanitize_identifier(request.target))
        if not target or not all(public_subject(room, s.id) for s in (actor, target)):
            raise HTTPException(400, "Choose another public creature")
        try:
            weapon_range.check_reach(5, request.distanceFeet, None)
            if args["bonus"]:
                check_bonus_strike(actor)
            size = unarmed.strike_size(actor, target)
            dc = unarmed.strike_dc(actor, request.dcAbility)
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        name = target.name
        if any(s.id != target.id and s.name == name for s in candidates.values()):
            name += f" ({target.id})"
        label = f"{unarmed.STRIKES[request.action]} · {name} · {size} · Check 5 ft reach"
        label += f" · {(request.dcAbility or 'strength').title()} DC {dc}"
        if args["bonus"]:
            label += " · Bonus Action"
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif kind == Kind.IMPROVISED:
        use = args["request"]
        label = f"Improvised {use.mode} · {use.objectName}"
        mode, attack, intent = declarations.TargetMode.SINGLE, True, args["intent"].strip()
    elif kind == Kind.INFLUENCE:
        if not checkpoint_ready(room):
            raise HTTPException(409, "Finish pending decisions first")
        try:
            target, appeal = influence.review(room, actor, args["request"], visible_sheets(room, player), args.get("turnId"))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        label = f"Influence {target.name}"
        mode, attack, intent = declarations.TargetMode.NONE, False, args["request"].approach
    elif kind == Kind.HIDE:
        try:
            label = hiding.describe(room, actor, args["request"], visible_sheets(room, player), args.get("turnId"))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif kind == Kind.FIRST_AID:
        if args.get("turnId") != declarations.turn(room):
            raise HTTPException(409, "Check the current turn before proposing first aid")
        patient = first_aid_target(room, player, actor, args["targetSheetId"], args["confirmed"])
        label = f"First aid · {patient.name} · DC 10 Wisdom (Medicine)"
        if patient.hp.current > 0:
            label += " · End knockout"
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif kind == Kind.HELP:
        try:
            request = args["request"]
            if isinstance(request, assistance.Distract):
                enemy, allies = assistance.distraction(room, actor, request, visible_sheets(room, player))
                names = ", ".join(s.name for s in allies) or "none"
                label = f"Help · Distract {enemy.name} within 5 feet · Allies · {names}"
            else:
                ally, _, _, proficiency = assistance.validate(room, actor, request, visible_sheets(room, player))
                label = f"Help · {ally.name} · {proficiency} · Confirm ally and proximity at check time"
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        mode, attack, intent = declarations.TargetMode.NONE, False, ""
    elif kind == Kind.VOLLEY:
        request = args["request"]
        try:
            plan = volley.allocate(room, actor, request, visible_sheets(room, player))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
        label, mode, attack = plan.label, declarations.TargetMode.NONE, False
        intent = request.intent
    else:
        label, mode, attack = declarations.describe(kind, actor, args)
        intent = args.get("intent", "").strip()
    if handler is roll_sheet_ability_check:
        if args.get("travelTask"):
            label = f"{room.rest_progress.stage.terrain} · {args['travelTask']} · {label}"
        label += senses.label(actor)
        if actor.weather and actor.weather.precipitation != Precipitation.CLEAR:
            label += " · " + actor.weather.precipitation.value
        if actor.weather and actor.weather.sandstorm:
            label += " · Desert sandstorm"
        check_bonus = equipment_bonus(actor, args["ability"], args.get("skill"), args.get("mapItem"),
                                      args.get("wayfinding"), args.get("crowbar"), args.get("leverage"))
        if check_bonus:
            label += f" · {check_bonus.label} · {check_bonus.description}"
    if args.get("directMount") is not None:
        label = f"Direct {actor.name} · {label}"
        actor = get_visible_sheet(room, player, args["sheet_id"])
    if len(intent) > 160:
        raise HTTPException(400, "Keep the intent under 161 characters")
    ruling = approved[1] if approved else declarations.Ruling()
    if handler is take_step_wind and args["request"].passenger is not None and (
        ruling.withinFiveFeet is False or ruling.distanceFeet is not None and not 0 <= ruling.distanceFeet <= 5
    ):
        raise HTTPException(409, "Choose a passenger within 5 feet")
    ids = ruling.targets if ruling.targets is not None else declarations.parse_targets(raw)
    if ids and args.get("damageSaveSucceeded") is not None:
        raise HTTPException(400, "Selected creatures resolve their own saves")
    if approved and not ids and approved[0].targets:
        raise HTTPException(400, "Choose recipients or decline the action")
    visible = {s.id: s for s in visible_sheets(room, player)}
    maximum = None
    if mode == declarations.TargetMode.GROUP:
        if group_request or raw is not None:
            detail, maximum = declarations.spell_group(
                declarations.find_spell(actor, args["spell_id"]), args, actor, visible, ids, declarations.turn(room))
            label += f" · {detail}"
        else:
            mode = declarations.TargetMode.SINGLE
    elif group_request:
        raise HTTPException(400, "This spell does not take a group trigger")
    if kind == Kind.SPELL and ids:
        mechanics = declarations.find_spell(actor, args["spell_id"]).mechanics
        if mechanics and mechanics.repeatedAttack:
            visible = {key: sheet for key, sheet in visible.items() if public_subject(room, key)}
    if kind == Kind.REPEAT and args.get("turnId") != declarations.turn(room):
        raise HTTPException(409, "The turn changed")
    if kind in (Kind.CONJURED, Kind.REPEAT) and mode == declarations.TargetMode.SINGLE:
        if not ids or not args["confirmed"]:
            raise HTTPException(409, "Choose a target and confirm melee reach")
        visible = {key: sheet for key, sheet in visible.items() if public_subject(room, key)}
    if args.get("flurryStrike") is not None:
        if ruling.withinFiveFeet is False or (kind == Kind.ATTACK and not ids):
            raise HTTPException(409, "Choose a target within 5 feet for this Flurry strike")
        if kind == Kind.UNARMED and args["request"].action not in unarmed.STRIKES:
            raise HTTPException(400, "Choose a Flurry strike")
        try:
            weapon = declarations.find_attack(actor, args["attackId"]) if kind == Kind.ATTACK else None
            flurry.key(actor, args["flurryStrike"], args["bonus"], weapon)
            label = f"{flurry.label(actor)} · {label}"
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    ability_weapon = handler is roll_sheet_ability_action and attack and declarations.find_attack(actor, args["action_id"])
    declarations.validate_targets(mode, ids, actor.id, visible)
    if kind == Kind.IMPROVISED and (len(ids) != 1 or ids[0] == actor.id):
        raise HTTPException(400, "Choose another target for the object")
    if ruling.cover.keys() - set(ids):
        raise HTTPException(400, "Rule on cover only for selected targets")
    blocked = any(cover_blocks(visible[key], actor.id, ruling.cover.get(key),
                               area=mode == declarations.TargetMode.AREA) for key in ids)
    if blocked and (approved or (kind != Kind.IMPROVISED and not args.get("reviewSight") and (is_dm(player)
                    or not declarations.needs_review(room.action_policy, kind, mode)))):
        raise HTTPException(409, "Total Cover blocks this target. Check the origin or remove the target.")
    if kind == Kind.REPEAT and args.get("hand"):
        try:
            arcane_hand.check_target(actor, args["hand"], visible.get(ids[0]) if ids else None, bool(args.get("castKey")))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    ranges = reach = None
    feet = args.get("distanceFeet")
    if kind == Kind.UNARMED and args["request"].action in unarmed.STRIKES:
        try:
            weapon_range.check_reach(5, ruling.distanceFeet, ruling.withinFiveFeet)
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    if kind == Kind.IMPROVISED and approved:
        if actor.underwater != approved[0].underwater:
            raise HTTPException(409, "Submersion changed. Declare again")
        try:
            transient, weapon = improvised.prepare(actor, use, ruling.improvised)
            ranges = weapon_range.limits(transient, weapon)
            reach = weapon_range.reach(transient, weapon)
            feet = ruling.distanceFeet
            if reach:
                ruling.withinFiveFeet = weapon_range.check_reach(reach, feet, ruling.withinFiveFeet)
            else:
                weapon_range.check(ranges, feet, ids, ruling.withinFiveFeet)
                ruling.withinFiveFeet = feet <= 5
            args["request"] = use.model_copy()
            args["request"]._ruling = ruling.improvised
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    if weapon_attack and (handler is not roll_sheet_ability_action or ability_weapon):
        try:
            weapon = ability_weapon or declarations.find_attack(actor, args["attackId"] if kind == Kind.ATTACK else args["equipmentInstanceId"])
            if handler is roll_sheet_bound_weapon_attack:
                label += f" · {weapon.name}"
            ranges = weapon_range.limits(actor, weapon, args.get("weaponOption"))
            reach = weapon_range.reach(actor, weapon, args.get("weaponOption"))
            if approved and (ranges != approved[0].ranges or reach != approved[0].reachFeet
                             or (ranges and actor.underwater != approved[0].underwater)):
                raise HTTPException(409, "Weapon range changed. Declare again")
            if ruling.distanceFeet is not None:
                feet = ruling.distanceFeet
            elif approved and (ranges or feet is not None) and ids != approved[0].targets:
                raise HTTPException(409, "Confirm distance for the new target")
            if reach:
                if feet is not None and not ids:
                    raise HTTPException(409, "Choose a target for this distance")
                ruling.withinFiveFeet = weapon_range.check_reach(reach, feet, ruling.withinFiveFeet)
            else:
                weapon_range.check(ranges, feet, ids, ruling.withinFiveFeet)
        except (ActionServiceError, ValueError) as error:
            raise HTTPException(409, str(error)) from error
        if ranges:
            ruling.withinFiveFeet = feet <= 5
    sight_requested = args.get("reviewSight")
    if sight_requested or ruling.targetSight is not None or ruling.defenderSeesAttacker is not None or ruling.nearbyEnemy is not None:
        if not attack or len(ids) != 1:
            raise HTTPException(400, "Choose one attack target for sight review")
    if ruling.nearbyEnemy is not None:
        try:
            ruling = nearby.confirmed_request(ruling, actor.id, ids[0], all_room_sheets(room))
        except ActionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    requires = declarations.needs_ruling(attack, visible.get(ids[0]) if ids else None, ruling)
    # A proposed melee distance cannot bypass the DM's close-hit and Prone ruling.
    if reach and not approved and ids and declarations.attack_needs_distance(visible[ids[0]]):
        requires = True
    if sight_requested and (ruling.targetSight is None or ruling.defenderSeesAttacker is None):
        requires = True
    if kind == Kind.IMPROVISED and not approved:
        requires = True
    if kind == Kind.INFLUENCE:
        if approved:
            if not ruling.influence or appeal != approved[0].influence:
                raise HTTPException(409, "Confirm the NPC response and current approach")
            args["request"] = args["request"].model_copy()
            args["request"]._decision = ruling.influence
        else:
            requires = True
    current = declarations.turn(room)
    if approved:
        original = approved[0]
        if (current != original.turn or label != original.label or mode != original.mode
                or original.owner != player.player_key):
            raise HTTPException(409, "The proposal changed. Decline and declare again.")
        if requires:
            raise HTTPException(409, "Confirm distance or sight for this target")
    elif requires or (not is_dm(player) and declarations.needs_review(room.action_policy, kind, mode)):
        if args.get("turnId") is not None and args["turnId"] != current:
            raise HTTPException(409, "The turn changed")
        if any(p.actor == actor.id for p in room.proposals.values()):
            raise HTTPException(409, "Withdraw your pending action before proposing another")
        proposal = declarations.Proposal(actor.id, player.player_key, current, handler, dict(args),
                                         label, mode, ids, intent, attack, list(visible), ranges=ranges, underwater=actor.underwater,
                                         reachFeet=reach, maximum=maximum,
                                         improvised=dict(mode=use.mode) if kind == Kind.IMPROVISED else None,
                                         influence=appeal if kind == Kind.INFLUENCE else None)
        room.last_review.pop(proposal.owner, None)
        room.proposals[proposal.id] = proposal
        await broadcast_sheet_state(room)
        return proposal, None
    if ids and not checkpoint_ready(room):
        raise HTTPException(409, "Finish the current decision first")
    selection = declarations.Selection(actor.id, list(ids), bool(ruling.withinFiveFeet),
                                         ruling.defenderSeesAttacker, targetSight=ruling.targetSight, distanceFeet=feet,
                                         cover=ruling.cover, nearbyEnemy=ruling.nearbyEnemy is not None) if ids else None
    return None, selection


async def resolve_selection(room):
    """Resume the same shared roll after each save, reroll, or interruption."""
    selection = room.selection
    while selection and checkpoint_ready(room):
        if selection.projectiles:
            sheets = {s.id: s for s in all_room_sheets(room)}
            try:
                if await offer_volley_defense(room, sheets, resolution_operations()):
                    break
            except ResolutionServiceError as error:
                raise HTTPException(error.status_code, error.detail) from error
            target_id, payload = selection.projectiles.pop(0)
            if target_id not in sheets or selection.actor not in sheets:
                raise HTTPException(409, "A selected participant is no longer available")
            try:
                if defenses.blocked(sheets[target_id], payload):
                    await resolve_pending_roll(room, payload, sheets[target_id], False, resolution_operations())
                    continue
                await held.resolve_projectile(room, sheets[selection.actor], sheets[target_id], payload,
                                              action_operations(), resolution_operations())
            except ResolutionServiceError as error:
                raise HTTPException(error.status_code, error.detail) from error
            continue
        roll = next((r for r in room.pending_rolls.values() if r.id == selection.roll_id), None)
        if not roll or not selection.remaining:
            room.selection = None
            break
        target_id = selection.remaining.pop(0)
        target = next((s for s in all_room_sheets(room) if s.id == target_id), None)
        if not target:
            raise HTTPException(409, "A selected target is no longer available")
        roll = replace(roll, cover=selection.cover.get(target_id))
        if roll.containsAttack:
            roll = replace(roll, nearbyEnemy=selection.nearbyEnemy, withinFiveFeet=selection.close,
                           defenderSeesAttacker=selection.sees, targetSight=selection.targetSight)
        try:
            await resolve_pending_roll(room, roll, target, bool(selection.remaining), resolution_operations())
        except ResolutionServiceError as error:
            raise HTTPException(error.status_code, error.detail) from error
    await after_checkpoint(broadcast_sheet_state)(room)


@app.post("/api/rooms/{room_id}/action-policy")
@gameplay_checkpoint
async def set_action_policy(room_id: str, playerKey: str, policy: ActionPolicy):
    if playerKey != "dm":
        raise HTTPException(403, "Only the DM can change action review")
    room = get_or_create_room(sanitize_room_id(room_id))
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    room.action_policy = policy
    await after_checkpoint(broadcast_sheet_state)(room)
    return {"actionPolicy": policy}


@app.post("/api/rooms/{room_id}/proposals/{proposal_id}/{decision}")
async def decide_action(room_id: str, proposal_id: str, decision: str, playerKey: str,
                        ruling: declarations.Ruling | None = None):
    room = get_or_create_room(sanitize_room_id(room_id))
    proposal = room.proposals.get(proposal_id)
    if not proposal:
        raise HTTPException(404, "This proposal is no longer pending")
    dm = playerKey == "dm"
    if not dm and (decision != "withdraw" or proposal.owner != playerKey):
        raise HTTPException(403, "Only the DM may decide this action")
    if decision in ("decline", "withdraw"):
        del room.proposals[proposal_id]
        if decision == "decline":
            room.last_review[proposal.owner] = f"Declined · {proposal.label}"
        await broadcast_sheet_state(room)
        return {"outcome": decision}
    if decision != "approve":
        raise HTTPException(400, "Unknown decision")
    if not checkpoint_ready(room):
        raise HTTPException(409, "Finish pending decisions first")
    return await proposal.handler(room.id, **proposal.arguments, _approved=(proposal, ruling or declarations.Ruling()))


def sheet_state_message(room: Room, player: Player) -> dict[str, Any]:
    sheets = visible_sheets(room, player)
    progress = room.rest_progress
    stage = progress.stage
    run = stage.sustained(progress.sustainedTravel) if stage else None
    return {
        "type": "sheet_state",
        "actionPolicy": room.action_policy.value,
        **({"thinIce": thin_ice.view(room.thin_ice)} if is_dm(player) else {}),
        "shortRests": {"taken": room.short_rests_taken, "target": room.short_rest_target},
        "restTiming": {**asdict(progress), "remaining": progress.remaining,
                       "terrainOptions": list(journey.Terrain),
                       "vessels": vessels.options() if is_dm(player) else [],
                       "draftOptions": {"vehicles": draft.WEIGHT, "pull": draft.PULL} if is_dm(player) else None,
                       "draftLabel": stage.draft.label if stage and stage.draft else None,
                       "encounterDistance": journey.TERRAIN[stage.terrain].distance if stage and is_dm(player) else None,
                       "marchDC": progress.march_dc if progress.marchSaves else None,
                       "sustainedMph": run.mph if run else None,
                       "rates": list(stage.rates(progress.mountMinutes, progress.travelMinutes,
                                                 progress.sustainedTravel, progress.waterMinutes)) if stage else [],
                       "meditationOptions": {s.id: duration for s in sheets if (duration := meditation_minutes(s))},
                       "choice": inspiration_rest.dice_choice(room.pending_rest, sheets, player.player_key)},
        "lastReview": room.last_review.get(player.player_key),
        "proposals": [p.public() for p in room.proposals.values() if is_dm(player) or p.owner == player.player_key],
        "roomId": room.id,
        "playerKey": player.player_key,
        "sheets": [project_sheet(sheet) for sheet in sheets],
        "inspirationAwards": visible_awards(room, sheets, player.player_key, is_dm(player)),
        "pendingSaveChoices": [
            room.pending_save.public()
        ] if room.pending_save and can_control_sheet_roll(player, room.pending_save.request.sheet) else [],
        "pendingInspiration": [
            room.pending_inspiration.public()
        ] if room.pending_inspiration and can_control_sheet_roll(player, room.pending_inspiration.sheet) else [],
        "pendingRolls": [roll_payload_to_dict(roll) for roll in visible_pending_rolls(room, player)],
        "pendingResolutionPrompts": [resolution_interceptor_prompt_to_dict(prompt) for prompt in visible_resolution_prompts(room, player)],
        "pendingRestPrompts": [serialize_dataclass(prompt) for prompt in visible_rest_prompts(room.pending_rest, player.player_key, is_dm(player))],
        "preparedProactiveResources": {
            sheet.id: enum_key(resource)
            for sheet in sheets
            if (resource := room.prepared_proactive_resources.get(sheet.id)) is not None
        },
        "rollHistory": [roll_log_entry_to_dict(entry) for entry in visible_roll_history(room, player)],
    }


def visible_sheets(room: Room, player: Player) -> list[CharacterSheet]:
    party_members = party_member_map(room.id)
    sheets = [
        token_to_sheet(token, room.id, room.hit_points.get(token.id), party_members=party_members)
        for token in room.tokens.values()
        if can_view_sheet(player, token)
    ]
    for sheet in sheets:
        if not is_dm(player) and sheet.activeConcentration and sheet.activeConcentration.repeatedAttack:
            state = sheet.activeConcentration.repeatedAttack
            if state.hand and state.hand.victim and not public_subject(room, state.hand.victim):
                state = replace(state, hand=replace(state.hand, victim=None, escapeDC=0))
            sheet.activeConcentration = replace(sheet.activeConcentration, repeatedAttack=replace(
                state, feyFear={k: v for k, v in state.feyFear.items() if public_subject(room, k)}))
        if not can_control_sheet_roll(player, sheet):
            sheet.readied = ()
        elif active := room.active_concentrations.get(sheet.id):
            sheet.heldSpell = active.held
    if room.encounter:
        target = next((s for s in sheets if s.id == room.encounter.currentParticipantId), None)
        if target and target.compulsoryDash and (active := escape_saves.applicable(room, target.id)):
            caster = next((s for s in sheets if s.id == active.casterSheetId), None)
            if caster and (is_dm(player) or public_subject(room, caster.id)):
                target.escapeSources = (caster.name,)
                target.escapeCast = active.movementSpell.castId
            else:
                target.escapeNeedsDm = True
    if room.descents or room.timed_conditions or any(r.timedRounds for r in room.pending_rolls.values()):
        from dnd_board.rules.timed_spells import cast_options
        names = {s.id: s.name for s in sheets}
        for sheet in sheets:
            if can_control_sheet_roll(player, sheet):
                sheet.timedCasts = cast_options(room, sheet, names)
    if room.protection_choice:
        target, amount = room.protection_choice
        for sheet in sheets:
            if sheet.id == target and can_control_sheet_roll(player, sheet):
                sheet.temporaryOffer = amount
    return sheets


def visible_pending_rolls(room: Room, player: Player, visible_token_ids: set[str] | None = None) -> list[RollPayload]:
    return [roll for roll in room.pending_rolls.values()
            if is_dm(player) or public_subject(room, roll.tokenId)]


def visible_resolution_prompts(room: Room, player: Player) -> list[ResolutionInterceptorPrompt]:
    if is_dm(player):
        return list(room.pending_resolution_prompts.values())
    return [prompt for prompt in room.pending_resolution_prompts.values() if prompt.ownerPlayerKey == player.player_key]


def private_result(room: Room, result: dict[str, Any]) -> bool:
    """Apply the same audience rules to a resumed HTTP response as its broadcast."""
    if "logEntry" not in result:
        return False
    entry_id = result["logEntry"]["id"]
    entry = next((item for item in reversed(room.roll_history) if item.id == entry_id), None)
    return entry is None or not public_roll(room, entry)


def visible_roll_history(room: Room, player: Player, visible_token_ids: set[str] | None = None) -> list[RollLogEntry]:
    return [entry for entry in room.roll_history if is_dm(player) or public_roll(room, entry)]


def get_visible_sheet(room: Room, player: Player, sheet_id: str) -> CharacterSheet | None:
    for sheet in visible_sheets(room, player):
        if sheet.id == sheet_id:
            return sheet
    return None


def can_view_sheet(player: Player, token: Token) -> bool:
    return is_dm(player) or token.kind == TokenKind.CHARACTER or token.tradeOpen is not None


def can_control_sheet_roll(player: Player, sheet: CharacterSheet) -> bool:
    return is_dm(player) or player.player_key == sheet.owner


def token_to_sheet(
    token: Token,
    campaign_id: str | None = None,
    current_hp: int | None = None,
    party_members: dict[str, PartyMember] | None = None,
) -> CharacterSheet:
    party_member = None
    if token.kind == TokenKind.CHARACTER:
        party_member = party_members.get(token.id) if party_members is not None else party_member_by_id(token.id, campaign_id)
    room = rooms.get(campaign_id or "")
    resource_overrides = room.resource_uses.get(token.id, {}) if room is not None else {}
    equipment_slot_overrides = room.equipment_slots.get(token.id, {}) if room is not None else {}
    sheet = build_character_sheet(
        token_id=token.id,
        kind=token.kind,
        name=token.name,
        owner=token.owner,
        avatar_url=token.avatarUrl,
        party_member=party_member,
        current_hp=current_hp,
        resource_overrides=resource_overrides,
        long_rest_capacity=room.long_rest_capacity.get(token.id) if room else None,
        equipment_slot_overrides=equipment_slot_overrides,
        challenge_rating=token.challengeRating,
        npc_stat_seed=token.npcStatSeed,
        printed_initiative=token.printedInitiative,
    )
    if room is not None:
        base_speed = sheet.speed
        sheet.hp = hit_points_after_max_increases(sheet.hp, room.max_hit_point_increases.get(token.id, []), increase_current=token.id not in room.hit_points)
        # The base sheet clamps to its natural maximum before temporary increases apply.
        if current_hp is not None and token.id in room.max_hit_point_increases and token.id in room.hit_points:
            sheet.hp.current = min(sheet.hp.max, max(0, current_hp))
        sheet.hp.temporary = room.temporary_hit_points.get(token.id, sheet.hp.temporary)
        sheet.hp = hit_points_after_max_reductions(sheet.hp, room.max_hit_point_reductions.get(token.id, []))
        sheet.conditions = room.condition_overrides.get(token.id, sheet.conditions)
        sheet.grapples = [g for g in room.grapples if token.id in (g.sourceId, g.targetId)]
        ground_oil.project(room, sheet)
        sheet.coating = room.coatings.get(token.id)
        sheet.burning = room.burning.get(token.id)
        sheet.intake = room.intake.get(token.id)
        sheet.weather = room.weather.get(token.id)
        sheet.ice = room.ice.get(token.id)
        sheet.temperature = room.temperatures.get(token.id)
        sheet.exposure = room.exposures.get(token.id)
        sheet.breathing = room.breathing.get(token.id)
        sheet.footwear = room.footwear.get(token.id)
        sheet.stowedFootwear = [dict(revision=revision, name=name)
                                for revision, name in room.stowed_footwear.get(token.id, {}).items()]
        sheet.naturalSleep = room.natural_sleep.get(token.id, False)
        sheet.voiceBlocked = room.voice_blocked.get(token.id, False)
        sheet.hidden = room.hiding.get(token.id)
        sheet.underwater = room.underwater.get(token.id, False)
        sheet.tradeOpen = token.tradeOpen
        sheet.deathSaves = room.death_saves.get(token.id)
        sheet.knockout = room.knockouts.get(token.id)
        from dnd_board.rules.shared.condition_effects import suppressed_conditions

        explicit = room.suppressed_conditions.get(token.id, [])
        protections.project(room, sheet)
        derived_suppressions = suppressed_conditions(sheet.conditions, explicit)
        derived_suppressions.update(sheet.conditionImmunities)
        sheet.suppressedConditions = list(dict.fromkeys([
            *explicit,
            *(condition for condition in sheet.conditions if condition in derived_suppressions),
        ]))
        from dnd_board.rules.descent import project as project_descent
        project_descent(room, sheet)
        if ConditionType.FRIGHTENED not in derived_suppressions and ConditionType.FRIGHTENED not in explicit:
            hit_restrictions.project_fear(room, sheet)
        sheet.ongoingEffects = list(room.ongoing_effects.get(token.id, []))
        sheet.exhaustionLevel = room.exhaustion_levels.get(token.id, sheet.exhaustionLevel)
        sheet.conditions = conditions_for_exhaustion_level(sheet.conditions, sheet.exhaustionLevel)
        sheet.damageResistances = merged_damage_defenses(sheet.damageResistances, room.damage_resistances.get(token.id, []))
        sheet.damageVulnerabilities = merged_damage_defenses(sheet.damageVulnerabilities, room.damage_vulnerabilities.get(token.id, []))
        sheet.damageImmunities = merged_damage_defenses(sheet.damageImmunities, room.damage_immunities.get(token.id, []))
        for active in sheet.ongoingEffects:
            for defense in active.effect.damageDefenses:
                defenses = {
                    RulesDamageDefenseType.RESISTANCE: sheet.damageResistances,
                    RulesDamageDefenseType.VULNERABILITY: sheet.damageVulnerabilities,
                    RulesDamageDefenseType.IMMUNITY: sheet.damageImmunities,
                }[defense.defense]
                if defense.operation == CollectionOperation.ADD and defense.damageType not in defenses:
                    defenses.append(defense.damageType)
                elif defense.operation == CollectionOperation.REMOVE:
                    defenses[:] = [damage_type for damage_type in defenses if damage_type != defense.damageType]
        sheet.damageResistances = effective_damage_resistance_list(sheet)
        active_concentration = room.active_concentrations.get(token.id)
        if active_concentration is not None:
            sheet.activeConcentration = active_concentration_status(active_concentration)
        sheet.speed = base_speed
    from dnd_board.character_sheet import apply_ongoing_ability_score_adjustments, ongoing_effect_abilities, refresh_passive_perception

    sheet.abilities.extend(ongoing_effect_abilities(sheet))
    apply_ongoing_ability_score_adjustments(
        sheet,
        adjust_armor_class=not (
            party_member is not None
            and party_member.sheet is not None
            and party_member.sheet.armorClass is not None
        ),
    )
    stage = room.rest_progress.stage if room else None
    if stage and sheet.id in stage.participants:
        sheet.travelChecks = dict(terrain=stage.terrain.value, revision=room.rest_progress.revision,
                                  checks=journey.TERRAIN[stage.terrain].checks())
    refresh_passive_perception(sheet, stage.check(sheet.id, AbilityType.WISDOM, SkillType.PERCEPTION) if stage else None)
    sheet.armorPreference = token.armorPreference
    if room and room.encounter:
        hit_restrictions.project(room.encounter, sheet)
        sheet.hitDefense = next((p.hitDefense for p in room.encounter.participantStates if p.participantId == sheet.id), None)
    sheet.armorClass = condition_adjusted_armor_class(sheet)
    movement.project_jumps(sheet, room.encounter if room else None)
    sheet.speed = condition_adjusted_speed_for_exhaustion(
        sheet.speed,
        sheet.conditions,
        sheet.exhaustionLevel,
        sheet.ongoingEffects,
        sheet.suppressedConditions,
    )
    movement.project(sheet, room.encounter if room else None)
    if room and room.encounter and room.encounter.currentParticipantId == sheet.id:
        sheet.compulsoryDash = any(movement.compelled_by(room, sheet.id, c)
                                   for c in sheet.conditions if c not in sheet.suppressedConditions)
    if room:
        arcane_hand.project(room, sheet)
        sheet.cannotStand = movement.laughter_blocks_standing(room, sheet.id)
    loads.project(sheet, room.loads.get(sheet.id) if room else None)
    movement.project_flight(sheet)
    sheet.entryConditionAllowsReaction = falling.condition_allows_entry(sheet)
    if room and sheet.id in ready.actors(room.encounter):
        sheet.readied = ready.declarations(room, sheet.id)
    from dnd_board.rules.shared.weapon_effects import projected_weapon_attack

    if room:
        from dnd_board.character_sheet import SpellParts

        if room.encounter:
            sheet.dodging = sheet.id in dodge.actors(room.encounter) and dodge.eligible(sheet)
            actions = [action for state in room.encounter.participantStates if state.participantId == sheet.id
                       for action in state.activeActions]
        else:
            actions = room.active_casts.get(sheet.id, [])
        flurry.project(sheet, actions)
        for cast in actions:
            if cast.key.kind != ActivationKind.SPELL:
                continue
            effect, slot, choice = map(int, cast.key.optionId.split(":"))
            sheet.spellParts.append(SpellParts(cast.key.sourceId, effect, slot, choice, cast.remainingPartIds, cast.key.pactSlot))
    sheet.circumstance = room.circumstances.get(sheet.id) if room else None
    from dnd_board.rules.martial_arts import strike_options
    sheet.attacks = strike_options(sheet, [projected_weapon_attack(sheet, attack) for attack in sheet.attacks])
    return sheet


async def create_attack_roll(room_id: str, sheet_id: str, player_key: str, attack_id: str, weapon_option: str | None = None, turn_id: str | None = None, bonus: bool = False, sequence: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_attack_action(room, player, sheet, attack_id, action_operations(), weapon_option=weapon_option,
                             turn_id=turn_id, bonus=bonus, sequence=sequence)
    )


async def create_damage_roll(room_id: str, sheet_id: str, player_key: str, attack_id: str, weapon_option: str | None = None, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_attack_action(
            room,
            player,
            sheet,
            attack_id,
            action_operations(),
            damage_only=True,
            weapon_option=weapon_option,
            turn_id=turn_id,
        )
    )


async def create_spell_attack_roll(room_id: str, sheet_id: str, player_key: str, spell_id: str, spell_slot_level: int | None = None, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_spell_attack_action(
            room,
            player,
            sheet,
            spell_id,
            spell_slot_level,
            action_operations(),
            turn_id,
        )
    )


async def create_bound_weapon_spell_roll(room_id: str, sheet_id: str, player_key: str, spell_id: str, effect_index: int, equipment_instance_id: str, choice_index: int | None, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_bound_weapon_spell_action(
            room,
            player,
            sheet,
            spell_id,
            effect_index,
            equipment_instance_id,
            choice_index,
            action_operations(),
            turn_id,
        )
    )


async def create_spell_damage_roll(room_id: str, sheet_id: str, player_key: str, spell_id: str, effect_index: int = 0, spell_slot_level: int | None = None, instance_index: int | None = None, damage_save_succeeded: bool | None = None, choice_index: int | None = None, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_spell_damage_action(
            room,
            player,
            sheet,
            spell_id,
            effect_index,
            spell_slot_level,
            instance_index,
            damage_save_succeeded,
            choice_index,
            action_operations(),
            turn_id,
        )
    )


async def create_spell_healing_roll(room_id: str, sheet_id: str, player_key: str, spell_id: str, effect_index: int = 0, spell_slot_level: int | None = None, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_spell_simple_action(
            room,
            player,
            sheet,
            spell_id,
            effect_index,
            spell_slot_level,
            action_operations(),
            action_type=SpellRollType.HEALING,
            turn_id=turn_id,
        )
    )


async def create_spell_temporary_hit_points_roll(room_id: str, sheet_id: str, player_key: str, spell_id: str, effect_index: int = 0, spell_slot_level: int | None = None, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_spell_simple_action(
            room,
            player,
            sheet,
            spell_id,
            effect_index,
            spell_slot_level,
            action_operations(),
            action_type=SpellRollType.TEMPORARY_HIT_POINTS,
            turn_id=turn_id,
        )
    )


async def create_spell_condition_roll(room_id: str, sheet_id: str, player_key: str, spell_id: str, effect_index: int = 0, spell_slot_level: int | None = None, choice_index: int | None = None, equipment_instance_id: str | None = None, turn_id: str | None = None,
                                      dash_mode: movement.SpeedMode | None = None, components_confirmed: bool = False) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_spell_simple_action(
            room,
            player,
            sheet,
            spell_id,
            effect_index,
            spell_slot_level,
            action_operations(),
            action_type=SpellRollType.EFFECT,
            dash_mode=dash_mode, components_confirmed=components_confirmed,
            choice_index=choice_index,
            equipment_instance_id=equipment_instance_id,
            turn_id=turn_id,
        )
    )


async def create_saving_throw_roll(room_id: str, sheet_id: str, player_key: str, ability_key: str, difficulty_class: int | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_ability_score_action(
            room,
            player,
            sheet,
            ability_key,
            action_operations(),
            saving_throw=True,
            difficulty_class=difficulty_class,
        )
    )


async def create_resource_roll(room_id: str, sheet_id: str, player_key: str, resource_id: str, action_id: str, turn_id: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_sheet_entry_action(
            room,
            player,
            sheet,
            resource_id,
            action_id,
            action_operations(),
            resource_entry=True,
            turn_id=turn_id,
        )
    )


async def create_ability_roll(room_id: str, sheet_id: str, player_key: str, ability_id: str, action_id: str, turn_id: str | None = None, weapon_option: str | None = None) -> dict[str, Any]:
    room, player, sheet = roll_context(room_id, sheet_id, player_key)
    return await action_service_response(
        create_sheet_entry_action(
            room,
            player,
            sheet,
            ability_id,
            action_id,
            action_operations(),
            resource_entry=False,
            turn_id=turn_id,
            weapon_option=weapon_option,
        )
    )


async def create_ad_hoc_dice_roll(room_id: str, player_key: str, dice: str, count: int) -> dict[str, Any]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-dice-roller", name="Dice Roller", player_key=normalize_player_key(player_key, room.id), websocket=None, room_id=room.id)
    return await action_service_response(
        create_ad_hoc_dice_action(room, player, dice, count, action_operations())
    )


def roll_context(room_id: str, sheet_id: str, player_key: str) -> tuple[Room, Player, CharacterSheet]:
    sanitized_room_id = sanitize_room_id(room_id)
    room = get_or_create_room(sanitized_room_id)
    player = Player(id="http-sheet-roll", name="Sheet Roller", player_key=normalize_player_key(player_key, room.id), websocket=None, room_id=room.id)
    sheet = get_visible_sheet(room, player, sanitize_identifier(sheet_id))
    if sheet is None:
        raise HTTPException(status_code=404, detail="Sheet not found")
    if not can_control_sheet_roll(player, sheet):
        raise HTTPException(status_code=403, detail="Cannot roll for this sheet")
    return room, player, sheet


def parse_rest_type(rest: str) -> RestType | None:
    normalized = sanitize_identifier(rest)
    if normalized in {"short", "short-rest", "shortrest"}:
        return RestType.SHORT_REST
    if normalized in {"long", "long-rest", "longrest"}:
        return RestType.LONG_REST
    return None


def hit_points_after_max_reductions(hp: HitPoints, reductions: list[ActiveMaxHitPointReduction]) -> HitPoints:
    reduction_total = sum(max(0, reduction.amount) for reduction in reductions)
    if reduction_total <= 0:
        return hp
    effective_max = max(1, hp.max - reduction_total)
    return HitPoints(current=min(hp.current, effective_max), max=effective_max, temporary=hp.temporary)


def hit_points_after_max_increases(hp: HitPoints, increases: list[ActiveMaxHitPointIncrease], *, increase_current: bool) -> HitPoints:
    increase_total = sum(max(0, increase.amount) for increase in increases)
    if increase_total <= 0:
        return hp
    effective_max = hp.max + increase_total
    effective_current = hp.current + increase_total if increase_current else min(hp.current, effective_max)
    return HitPoints(current=effective_current, max=effective_max, temporary=hp.temporary)



def roll_queue_key(roll: RollPayload) -> tuple[str, str, str, str]:
    return roll.queue_key()


def remove_pending_rolls_for_token(room: Room, token_id: str, *, keep_timed=False) -> None:
    for key, roll in list(room.pending_rolls.items()):
        if roll.tokenId != token_id or (keep_timed and roll.timedRounds):
            continue
        room.pending_rolls.pop(key, None)


def roll_can_apply_damage(roll: RollPayload) -> bool:
    if roll.resolution == RollResolutionMode.APPLY_DAMAGE:
        return True
    if roll.pendingEffect is None:
        return False
    from dnd_board.rules.shared.character_effects import first_damage_effect

    return first_damage_effect(roll.pendingEffect) is not None


def failed_save_ability(roll: RollPayload) -> AbilityType | None:
    return roll.damageSavingThrow if roll.damageSaveSucceeded is False else None


def failed_save_dc(roll: RollPayload) -> int | None:
    return roll.damageSaveDc if roll.damageSaveSucceeded is False else None


def all_room_sheets(room: Room) -> list[CharacterSheet]:
    player = Player(id="interceptor-dm", name="DM", player_key="dm", websocket=None, room_id=room.id)
    return visible_sheets(room, player)


def source_sheet_for_roll(room: Room, roll: RollPayload) -> CharacterSheet | None:
    token = room.tokens.get(roll.tokenId)
    if token is None:
        return None
    return token_to_sheet(token, room.id, room.hit_points.get(token.id))


def sheet_conditions(sheet_id: str, campaign_id: str) -> list[ConditionType]:
    room = rooms.get(campaign_id)
    manifest = room.party if room else load_party_manifest_config(campaign_asset_dir("party", campaign_id) / "party.json")
    if manifest is None:
        return []
    member = next((candidate for candidate in manifest.members if candidate.id == sheet_id), None)
    if member is None or member.sheet is None or member.sheet.conditions is None:
        return []
    return list(member.sheet.conditions)


def party_member_by_id(member_id: str, campaign_id: str | None = None) -> PartyMember | None:
    return party_member_map(campaign_id).get(member_id)


def party_member_map(campaign_id: str | None = None) -> dict[str, PartyMember]:
    return {member.id: member for member in load_party_members(campaign_id)}


async def broadcast(room: Room, message: dict[str, Any]) -> None:
    entry = None
    if "logEntry" in message:
        entry = next((item for item in reversed(room.roll_history) if item.id == message["logEntry"]["id"]), None)
    disconnected: list[Player] = []
    for player in list(room.players.values()):
        if not is_dm(player):
            if "logEntry" in message and (entry is None or not public_roll(room, entry)):
                continue
            if message["type"] == "resolution_prompt_created" and message["prompt"]["ownerPlayerKey"] != player.player_key:
                continue
        try:
            await send(player, message)
        except (RuntimeError, WebSocketDisconnect):
            disconnected.append(player)

    for player in disconnected:
        await leave_room(player)


async def send(player: Player, message: dict[str, Any]) -> None:
    if player.websocket is None:
        return
    await player.websocket.send_text(json.dumps(message))


def can_control_token(player: Player, token: Token) -> bool:
    return player_can_control_token(player, token)


def is_dm(player: Player) -> bool:
    return player_is_dm(player)


def sanitize_room_id(room_id: str) -> str:
    sanitized = "".join(character for character in room_id.strip().lower() if character.isalnum() or character == "-")
    return sanitized[:40] or "table"


def normalize_player_key(player_key: str, campaign_id: str | None = None) -> str:
    normalized = player_key.strip().lower()
    if normalize_party_member_id(normalized, "") == normalized:
        return normalized
    party_members = load_party_members(campaign_id)
    valid_player_keys = {member.owner for member in party_members}
    if normalized in valid_player_keys or normalized == "dm":
        return normalized
    for member in party_members:
        if sanitize_identifier(member.name) == sanitize_identifier(normalized):
            return member.owner
    return "player-1"


def save_room_to_disk(room: Room) -> None:
    prior_conditions, prior_sleep = room.condition_overrides, room.natural_sleep
    sleep.reconcile(room, normalize_party_member_id)
    if room.party:
        for i, member in enumerate(room.party.members, 1):
            config = member.sheet
            if config and config.pactWeaponId:
                actor = normalize_party_member_id(member.id, f"player-{i}")
                if ConditionType.DEAD in room.condition_overrides.get(actor, config.conditions or []):
                    weapon_bonds.end_bond(room, config, actor)
    # A reaction or turn transition cannot be reconstructed without its pending decision.
    unarmed.end_invalid_holds(room)
    arcane_hand.end_invalid_holds(room)
    prior = room.encounter
    # A benefit lost during the turn cannot return when the impediment clears.
    for actor in dodge.actors(prior):
        token = room.tokens.get(actor)
        if token is None or not dodge.eligible(token_to_sheet(token, room.id, room.hit_points.get(actor))):
            dodge.end(room, actor)
    # Apply loss of grip before projecting even a deferred checkpoint's response.
    previous_party, previous_slots, previous_effects = room.party, room.equipment_slots, room.ongoing_effects
    previous_descents, previous_impacts = room.descents, room.impacts
    held_gear.release(room, normalize_party_member_id)
    if room.casting_notifications is None and checkpoint_ready(room):
        try:
            write_room_save(room, save_path(room.id))
        except (OSError, ValueError):
            room.condition_overrides, room.natural_sleep = prior_conditions, prior_sleep
            room.party, room.equipment_slots, room.ongoing_effects = previous_party, previous_slots, previous_effects
            room.descents, room.impacts = previous_descents, previous_impacts
            room.encounter = prior
            raise


def checkpoint_ready(room: Room) -> bool:
    return not (room.protection_choice or room.pending_cast or room.pending_save or room.inspiration_awards or room.pending_inspiration or room.pending_effect_executions or room.pending_resolution_prompts or room.pending_rest
                or room.encounter and room.encounter.status == EncounterStatus.TRANSITIONING)


def save_room_if_concentration_changed(room: Room, resolution: RollResolution) -> None:
    if resolution.concentrationUpdates:
        save_room_to_disk(room)


async def load_room_from_disk(room: Room, player: Player) -> bool:
    if not is_dm(player):
        return False

    saved = read_room_save(existing_save_path(room.id))
    if saved is None:
        return False
    saved_board_id = valid_saved_board_id(saved, room.id)
    saved_board = get_board(saved_board_id, room.id) or fallback_board()
    saved_tokens = saved_tokens_from_data(saved, saved_board, room.id)
    if saved_tokens is None:
        return False

    restored = build_room(room.id, saved)
    for f in fields(Room):
        if f.name != "players":
            setattr(room, f.name, getattr(restored, f.name))
    await broadcast_sheet_state(room)
    await broadcast_room_state(room)
    return True


def valid_saved_board_id(saved: LoadedRoomSave | None, campaign_id: str) -> str:
    default_id = default_board_id(campaign_id)
    if saved is None or get_board(saved.board_id, campaign_id) is None:
        return default_id
    return saved.board_id


def saved_tokens_from_data(
    saved: LoadedRoomSave | None,
    board: Board,
    campaign_id: str,
) -> list[Token] | None:
    if saved is None:
        return None
    try:
        return [token_from_dict(token, board, campaign_id) for token in saved.tokens]
    except (KeyError, TypeError, ValueError):
        return None


def saved_fog_from_data(saved: LoadedRoomSave | None, board: Board) -> FogState:
    if saved is None:
        return default_fog()
    try:
        return fog_from_dict(saved.fog, board)
    except (TypeError, ValueError):
        return default_fog()


def saved_printed_initiative(raw: Any) -> PrintedInitiative | None:
    if isinstance(raw, dict) and type(raw.get("modifier")) is int and type(raw.get("score")) is int:
        return PrintedInitiative(raw["modifier"], raw["score"])
    return None


def token_from_dict(data: dict[str, Any], board: Board | None = None, campaign_id: str | None = None) -> Token:
    active_board = board or fallback_board()

    return Token(
        id=str(data["id"]),
        kind=token_kind_from_value(data.get("kind")),
        name=str(data["name"]),
        owner=normalize_owner(str(data["owner"]), campaign_id),
        color=DEFAULT_TOKEN_COLOR,
        x=clamp(to_float(data["x"]), 0, active_board.width),
        y=clamp(to_float(data["y"]), 0, active_board.height),
        radius=clamp(to_float(data["radius"]), MIN_TOKEN_RADIUS, MAX_TOKEN_RADIUS),
        inScene=bool(data["inScene"]),
        armorPreference=data.get("armorPreference") if isinstance(data.get("armorPreference"), str) else None,
        challengeRating=validated_rating(data.get("challengeRating")),
        printedInitiative=saved_printed_initiative(data.get("printedInitiative")),
        npcStatSeed=data.get("npcStatSeed") if isinstance(data.get("npcStatSeed"), str) else None,
        tradeOpen=data.get("tradeOpen") if type(data.get("tradeOpen")) is bool else None,
        avatarUrl=str(data["avatarUrl"]) if data.get("avatarUrl") else None,
        lockedBy=None,
    )


def token_kind_from_value(value: Any) -> TokenKind:
    normalized = str(value or "").strip().replace("-", "_").replace(" ", "_").upper()
    if normalized in {TokenKind.ASSET.name, enum_key(TokenKind.ASSET).upper()}:
        return TokenKind.ASSET
    return TokenKind.CHARACTER


def default_fog() -> FogState:
    return FogState(hideMode=False, brushSize=120, revealedAreas=[])


def fallback_board() -> Board:
    return blank_board()


def blank_board() -> Board:
    return Board(id="-", name="-", url=None, width=BOARD_WIDTH, height=BOARD_HEIGHT)


def default_board_id(campaign_id: str | None = None) -> str:
    boards = list_boards(campaign_id)
    return boards[0].id if boards else blank_board().id


def list_boards(campaign_id: str | None = None) -> list[Board]:
    boards: list[Board] = [blank_board()]
    for path in list_image_files(campaign_asset_dir("boards", campaign_id), BOARD_DIR):
        board_id = sanitize_identifier(path.stem)
        if not board_id:
            continue
        dimensions = image_dimensions(path)
        if dimensions is None:
            continue
        width, height = dimensions
        boards.append(Board(id=board_id, name=humanize_asset_name(path.stem), url=campaign_file_url("boards", path, campaign_id), width=width, height=height))
    return boards


def load_party_members(campaign_id: str | None = None) -> list[PartyMember]:
    room = rooms.get(campaign_id or "")
    if room and room.party and room.party.members:
        return members_from_config(room.party, campaign_id)[:MAX_PLAYERS]
    configured = load_party_members_from_manifest(campaign_asset_dir("party", campaign_id) / "party.json", campaign_id)
    if configured:
        return configured[:MAX_PLAYERS]

    members: list[PartyMember] = []
    for index, path in enumerate(list_image_files(campaign_asset_dir("party", campaign_id))[:MAX_PLAYERS], start=1):
        player_id = f"player-{index}"
        members.append(
            PartyMember(
                id=player_id,
                name=humanize_asset_name(path.stem),
                owner=player_id,
                avatarUrl=campaign_file_url("party", path, campaign_id),
                abilityScores=None,
                maxHp=None,
            )
        )
    return members or default_party_members()


def update_party_member_config(campaign_id: str, member_id: str, update: Any) -> PartyMemberConfig | None:
    room = get_or_create_room(campaign_id)
    if room.party is None:
        return None
    for index, current in enumerate(room.party.members):
        if normalize_party_member_id(current.id, "") == member_id:
            member = deepcopy(current)
            update(member)
            room.party.members[index] = member
            return member
    return None


def save_party_member_config(campaign_id: str, member: PartyMemberConfig) -> PartyMemberConfig:
    room = get_or_create_room(campaign_id)
    if room.party is None:
        room.party = PartyManifest(members=[])
    room.party.members.append(member)
    return member


def writable_party_manifest_path(campaign_id: str) -> Path:
    return find_writable_party_manifest_path(campaign_paths(), campaign_id)


def refresh_party_token(room: Room, member: PartyMemberConfig) -> None:
    token = room.tokens.get(member.id)
    if token is None:
        token = party_member_to_token(
            PartyMember(
                id=member.id,
                name=member.name,
                owner=member.id,
                avatarUrl=None,
                abilityScores=member.abilityScores,
                maxHp=member.maxHp,
                sheet=member.sheet,
            ),
            len([candidate for candidate in room.tokens.values() if candidate.kind == TokenKind.CHARACTER]),
        )
        room.tokens[member.id] = token
    token.name = member.name
    token.owner = member.id


def load_party_manifest_config(path: Path) -> PartyManifest | None:
    return load_party_manifest(path)


def set_member_conditions(member: PartyMemberConfig, conditions: list[ConditionType]) -> None:
    if member.sheet is None:
        member.sheet = PartyMemberSheet()
    member.sheet.conditions = conditions or None


def persist_sheet_conditions(
    campaign_id: str,
    sheet_id: str,
    conditions: list[ConditionType],
) -> None:
    update_party_member_config(
        campaign_id,
        sheet_id,
        lambda member: set_member_conditions(member, conditions),
    )


def set_member_damage_defense(member: PartyMemberConfig, defense: DamageDefenseType, damage_type: DamageType, active: bool) -> None:
    if member.sheet is None:
        member.sheet = PartyMemberSheet()
    if defense == DamageDefenseType.RESISTANCE:
        member.sheet.damageResistances = updated_damage_defense_list(member.sheet.damageResistances or [], damage_type, active)
        return
    if defense == DamageDefenseType.VULNERABILITY:
        member.sheet.damageVulnerabilities = updated_damage_defense_list(member.sheet.damageVulnerabilities or [], damage_type, active)
        return
    member.sheet.damageImmunities = updated_damage_defense_list(member.sheet.damageImmunities or [], damage_type, active)


def set_room_damage_defense(room: Room, sheet_id: str, defense: DamageDefenseType, damage_type: DamageType, active: bool) -> None:
    damage_defenses = room_damage_defenses(room, defense)
    updated = updated_damage_defense_list(damage_defenses.get(sheet_id, []), damage_type, active)
    if updated is None:
        damage_defenses.pop(sheet_id, None)
    else:
        damage_defenses[sheet_id] = updated


def room_damage_defenses(room: Room, defense: DamageDefenseType) -> dict[str, list[DamageType]]:
    if defense == DamageDefenseType.RESISTANCE:
        return room.damage_resistances
    if defense == DamageDefenseType.VULNERABILITY:
        return room.damage_vulnerabilities
    return room.damage_immunities


def updated_damage_defense_list(defenses: list[DamageType], damage_type: DamageType, active: bool) -> list[DamageType] | None:
    if active and damage_type not in defenses:
        return [*defenses, damage_type]
    if not active:
        return [defense for defense in defenses if defense != damage_type] or None
    return list(defenses) or None


def merged_damage_defenses(sheet_defenses: list[DamageType], room_defenses: list[DamageType]) -> list[DamageType]:
    merged = list(sheet_defenses)
    for defense in room_defenses:
        if defense not in merged:
            merged.append(defense)
    return merged


def load_party_members_from_manifest(path: Path, campaign_id: str | None = None) -> list[PartyMember]:
    if not path.is_file():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    manifest = party_manifest_from_dict(data)
    if manifest is None:
        return []

    return members_from_config(manifest, campaign_id)


def members_from_config(manifest: PartyManifest, campaign_id: str | None) -> list[PartyMember]:
    members: list[PartyMember] = []
    seen: set[str] = set()
    for index, raw_member in enumerate(manifest.members, start=1):
        fallback_id = f"player-{index}"
        player_id = normalize_party_member_id(raw_member.id or fallback_id, fallback_id)
        if player_id in seen:
            continue
        seen.add(player_id)

        image_path = party_image_path(raw_member.image or "", campaign_id)
        members.append(
            PartyMember(
                id=player_id,
                name=raw_member.name.strip()[:40] or humanize_asset_name(player_id),
                owner=player_id,
                avatarUrl=campaign_file_url("party", image_path, campaign_id) if image_path is not None else None,
                abilityScores=raw_member.abilityScores,
                maxHp=raw_member.maxHp,
                sheet=raw_member.sheet,
            )
        )
    return members


def normalize_party_member_id(value: str, fallback: str) -> str:
    return normalize_repository_member_id(campaign_paths(), value, fallback)


def party_image_path(filename: str, campaign_id: str | None = None) -> Path | None:
    if not filename:
        return None
    path = campaign_asset_dir("party", campaign_id) / Path(filename).name
    return path if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"} else None


def default_party_members() -> list[PartyMember]:
    return [
        PartyMember(id=f"player-{index + 1}", name=f"Player {index + 1}", owner=f"player-{index + 1}", avatarUrl=None, abilityScores=None, maxHp=None)
        for index in range(4)
    ]


def get_board(board_id: str, campaign_id: str | None = None) -> Board | None:
    normalized = sanitize_identifier(board_id)
    for board in list_boards(campaign_id):
        if board.id == normalized:
            return board
    return None


def board_to_dict(board: Board) -> dict[str, Any]:
    data = asdict(board)
    if data["url"] is None:
        data.pop("url")
    return data


def image_dimensions(path: Path) -> tuple[int, int] | None:
    try:
        with Image.open(path) as image:
            return image.size
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        return None



def humanize_asset_name(asset_name: str) -> str:
    return humanize_name(asset_name)


def list_assets() -> list[Asset]:
    return list_assets_from_dir(TokenKind.ASSET, SHARED_ASSET_DIR)


def list_assets_from_dir(kind: TokenKind, directory: Path) -> list[Asset]:
    assets: list[Asset] = []
    for path in list_image_files(directory):
        asset_id = sanitize_identifier(path.stem)
        if not asset_id:
            continue
        assets.append(Asset(id=asset_id, kind=kind, name=humanize_asset_name(path.stem), avatarUrl=asset_file_url(path)))
    return assets


def get_asset(asset_kind: str, asset_id: str) -> Asset | None:
    normalized_kind = asset_kind.strip().lower()
    normalized_id = sanitize_identifier(asset_id)
    for asset in list_assets():
        if enum_key(asset.kind) == normalized_kind and asset.id == normalized_id:
            return asset
    return None


def asset_to_dict(asset: Asset) -> dict[str, Any]:
    data = asdict(asset)
    data["kind"] = enum_key(asset.kind)
    return data


def normalize_owner(owner: str, campaign_id: str | None = None) -> str:
    normalized = owner.strip().lower()
    if normalized == "dm":
        return normalized
    return normalize_player_key(normalized, campaign_id)


def next_dynamic_token_number(tokens: list[Token]) -> int:
    highest = 0
    for token in tokens:
        if token.kind == TokenKind.CHARACTER:
            continue
        try:
            highest = max(highest, int(token.id.rsplit("-", 1)[1]))
        except (IndexError, ValueError):
            continue
    return highest + 1


def active_campaign(campaign_id: str | None = None) -> Campaign:
    return find_active_campaign(campaign_paths(), campaign_id)


def get_campaign(campaign_id: str) -> Campaign | None:
    return find_campaign(campaign_paths(), campaign_id)


def campaign_asset_dir(directory_name: str, campaign_id: str | None = None) -> Path:
    return find_campaign_asset_dir(campaign_paths(), directory_name, campaign_id)


def campaign_save_dir(campaign_id: str | None = None) -> Path:
    return find_campaign_save_dir(campaign_paths(), campaign_id)


def save_path(room_id: str) -> Path:
    return find_save_path(campaign_paths(), room_id)


def existing_save_path(room_id: str) -> Path:
    return find_existing_save_path(campaign_paths(), room_id)


def list_image_files(*directories: Path) -> list[Path]:
    seen: set[str] = set()
    paths: list[Path] = []
    for directory in directories:
        if not directory.exists():
            continue
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                continue
            asset_id = sanitize_identifier(path.stem)
            if not asset_id or asset_id in seen:
                continue
            seen.add(asset_id)
            paths.append(path)
    return paths


def asset_file_url(path: Path) -> str:
    if path.parent == SHARED_ASSET_DIR:
        return f"/shared/assets/{path.name}"
    return f"/shared/assets/{path.name}"


def campaign_file_url(directory_name: str, path: Path, campaign_id: str | None = None) -> str:
    campaign = active_campaign(campaign_id)
    campaign_directory = campaign_asset_dir(directory_name, campaign.id)
    if path.parent == campaign_directory:
        return f"/campaigns/{campaign.id}/{directory_name}/{path.name}"
    if path.parent == BOARD_DIR:
        return f"/boards/{path.name}"
    return f"/campaigns/{campaign.id}/{directory_name}/{path.name}"


def fog_from_dict(data: dict[str, Any], board: Board | None = None) -> FogState:
    active_board = board or fallback_board()
    return FogState(
        hideMode=bool(data.get("hideMode", False)),
        brushSize=clamp(to_float(data.get("brushSize", 120)), 20, 360),
        revealedAreas=[
            RevealedArea(
                x=clamp(to_float(area.get("x")), 0, active_board.width),
                y=clamp(to_float(area.get("y")), 0, active_board.height),
                radius=clamp(to_float(area.get("radius", 120)), 20, 360),
            )
            for area in data.get("revealedAreas", [])
            if isinstance(area, dict)
        ],
    )


def convert_avatar_to_png(content: bytes) -> bytes:
    try:
        with Image.open(BytesIO(content)) as image:
            image.load()
            image.thumbnail((512, 512))
            converted = image.convert("RGBA")
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise HTTPException(status_code=400, detail="Avatar must be a valid image file") from error

    output = BytesIO()
    converted.save(output, format="PNG", optimize=True)
    return output.getvalue()


def to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0


def clamp(value: float, minimum: float, maximum: float) -> float:
    return min(maximum, max(minimum, value))




dist_dir = Path(__file__).resolve().parent.parent / "dist"
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR, check_dir=False), name="uploads")
app.mount("/shared", StaticFiles(directory=SHARED_DIR, check_dir=False), name="shared")
app.mount("/boards", StaticFiles(directory=BOARD_DIR, check_dir=False), name="boards")
if dist_dir.exists():
    app.mount("/assets", StaticFiles(directory=dist_dir / "assets", check_dir=False), name="assets")

    @app.get("/{path:path}")
    async def serve_client(path: str) -> FileResponse:
        target = dist_dir / path
        if path and target.is_file():
            return FileResponse(target)
        return FileResponse(dist_dir / "index.html")
