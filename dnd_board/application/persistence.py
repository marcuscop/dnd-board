from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from tempfile import NamedTemporaryFile
from pathlib import Path
from typing import Any

from dnd_board.application.campaign_state import MAX_SHORT_REST_TARGET, CampaignRuntime, decode, encode
from dnd_board.application.room_state import (
    ActiveConcentration,
    ActiveConditionSource,
    ActiveMaxHitPointIncrease,
    ActiveMaxHitPointReduction,
    FogState,
    Room,
    Token,
)
from dnd_board.character_sheet import (
    ConditionType, HeldSpell, MovementSpell, TurnProtection, SustainedArea, ConjuredWeapon, RepeatedAttack,
    PartyManifest,
    RestType,
    ResourceId,
    RollSource,
    SpellId,
    enum_key,
    enum_label,
    enum_value,
    sanitize_identifier,
    typed_json_from_value,
    typed_json_to_value,
)
from dnd_board.rules.shared.effects import ActiveOngoingEffect, ActiveScheduledEffect


@dataclass(frozen=True)
class CampaignState:
    id: str
    runtime: CampaignRuntime
    party: PartyManifest | None
    board_id: str
    tokens: tuple[dict[str, Any], ...]
    fog: dict[str, Any]
    resource_uses: dict[str, dict[str, int]]
    max_hit_point_increases: dict[str, list[ActiveMaxHitPointIncrease]]
    max_hit_point_reductions: dict[str, list[ActiveMaxHitPointReduction]]
    exhaustion_levels: dict[str, int]
    suppressed_conditions: dict[str, list[ConditionType]]
    active_concentrations: dict[str, ActiveConcentration]
    ongoing_effects: dict[str, list[ActiveOngoingEffect]]
    scheduled_effects: dict[str, list[ActiveScheduledEffect]]


    @classmethod
    def from_room(cls, room: Room) -> CampaignState:
        runtime = CampaignRuntime(**{f.name: getattr(room, f.name) for f in fields(CampaignRuntime)})
        tokens = tuple(token_to_dict(token, saving=True) for token in room.tokens.values())
        for token in tokens:
            token.pop("lockedBy", None)
        return cls(
            id=room.id, runtime=runtime, party=room.party, board_id=room.board_id,
            tokens=tokens, fog=fog_to_dict(room.fog), resource_uses=room.resource_uses,
            max_hit_point_increases=room.max_hit_point_increases,
            max_hit_point_reductions=room.max_hit_point_reductions,
            exhaustion_levels=room.exhaustion_levels, suppressed_conditions=room.suppressed_conditions,
            active_concentrations=room.active_concentrations, ongoing_effects=room.ongoing_effects,
            scheduled_effects=room.scheduled_effects,
        )


LoadedRoomSave = CampaignState
SCHEMA_VERSION = 1


def load_room(path: Path) -> CampaignState | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("tokens"), list):
        return None

    version = data.get("schemaVersion", 0)
    if version not in (0, SCHEMA_VERSION):
        raise ValueError(f"Unsupported campaign version {version}")
    runtime = decode(data["runtime"], CampaignRuntime) if version else CampaignRuntime()
    if runtime.short_rest_target is not None:
        runtime.short_rest_target = max(0, min(runtime.short_rest_target, MAX_SHORT_REST_TARGET))
    if version and "short_rests_taken" not in data["runtime"]:
        # Older snapshots have one public history event per completed party rest.
        for event in reversed(runtime.events):
            if event.kind != "rest" or event.subjectId or event.dmOnly:
                continue
            if event.summary == enum_label(RestType.LONG_REST):
                break
            if event.summary == enum_label(RestType.SHORT_REST):
                runtime.short_rests_taken += 1
    party = typed_json_to_value(data.get("party"), PartyManifest)
    if data.get("party") is not None and not isinstance(party, PartyManifest):
        raise ValueError("Invalid saved party")
    tokens = tuple(token for token in data["tokens"] if isinstance(token, dict))
    fog = data.get("fog") if isinstance(data.get("fog"), dict) else {}
    resources = decode(data["resources"], dict[str, dict[str, int]]) if version else _resource_uses(data.get("resources"))
    # Early migrations lowercased tracker IDs. Preserve newer canonical entries
    # when both spellings exist and leave custom IDs alone.
    for entries in resources.values():
        for resource in ResourceId:
            key = enum_key(resource)
            if key.lower() != key and key.lower() in entries:
                entries.setdefault(key, entries.pop(key.lower()))
    return CampaignState(
        id=str(data.get("roomId", path.stem)), runtime=runtime, party=party,
        board_id=str(data.get("boardId", "")),
        tokens=tokens,
        fog=fog,
        resource_uses=resources,
        max_hit_point_increases=_max_hit_point_increases(data.get("maxHitPointIncreases")),
        max_hit_point_reductions=_max_hit_point_reductions(data.get("maxHitPointReductions")),
        exhaustion_levels=_exhaustion_levels(data.get("exhaustionLevels")),
        suppressed_conditions=_suppressed_conditions(data.get("suppressedConditions")),
        active_concentrations=_active_concentrations(data.get("activeConcentrations")),
        ongoing_effects=_active_effects(data.get("ongoingEffects"), ActiveOngoingEffect),
        scheduled_effects=_active_effects(data.get("scheduledEffects"), ActiveScheduledEffect),
    )


def _resource_uses(raw: Any) -> dict[str, dict[str, int]]:
    if not isinstance(raw, dict):
        return {}
    resources: dict[str, dict[str, int]] = {}
    for raw_sheet_id, raw_resources in raw.items():
        if not isinstance(raw_resources, dict):
            continue
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        entries: dict[str, int] = {}
        for raw_resource_id, raw_current in raw_resources.items():
            try:
                # Resource overrides use the exact case-sensitive tracker ID (e.g. secondWind).
                key = str(raw_resource_id)
                sanitized = sanitize_identifier(key)
                entries[key if key.lower() == sanitized else sanitized] = max(0, int(raw_current))
            except (TypeError, ValueError):
                continue
        if sheet_id and entries:
            resources[sheet_id] = entries
    return resources


def _exhaustion_levels(raw: Any) -> dict[str, int]:
    if not isinstance(raw, dict):
        return {}
    levels: dict[str, int] = {}
    for raw_sheet_id, raw_level in raw.items():
        try:
            level = max(0, min(6, int(raw_level)))
        except (TypeError, ValueError):
            continue
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        if sheet_id and level:
            levels[sheet_id] = level
    return levels


def _suppressed_conditions(raw: Any) -> dict[str, list[ConditionType]]:
    if not isinstance(raw, dict):
        return {}
    loaded: dict[str, list[ConditionType]] = {}
    for raw_sheet_id, raw_conditions in raw.items():
        if not isinstance(raw_conditions, list):
            continue
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        conditions = [
            condition
            for value in raw_conditions
            if (condition := enum_value(ConditionType, value)) is not None
        ]
        if sheet_id and conditions:
            loaded[sheet_id] = list(dict.fromkeys(conditions))
    return loaded


def _max_hit_point_increases(raw: Any) -> dict[str, list[ActiveMaxHitPointIncrease]]:
    if not isinstance(raw, dict):
        return {}
    loaded: dict[str, list[ActiveMaxHitPointIncrease]] = {}
    for raw_sheet_id, raw_increases in raw.items():
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        increases: list[ActiveMaxHitPointIncrease] = []
        for value in raw_increases if isinstance(raw_increases, list) else []:
            if not isinstance(value, dict):
                continue
            source = typed_json_to_value(value.get("source"), RollSource)
            try:
                amount = max(0, int(value.get("amount")))
            except (TypeError, ValueError):
                continue
            if source is not None and amount:
                increases.append(ActiveMaxHitPointIncrease(amount, source, str(value.get("sourceName") or source.sourceId)))
        if sheet_id and increases:
            loaded[sheet_id] = increases
    return loaded


def _max_hit_point_reductions(raw: Any) -> dict[str, list[ActiveMaxHitPointReduction]]:
    if not isinstance(raw, dict):
        return {}
    loaded: dict[str, list[ActiveMaxHitPointReduction]] = {}
    for raw_sheet_id, raw_reductions in raw.items():
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        reductions: list[ActiveMaxHitPointReduction] = []
        for value in raw_reductions if isinstance(raw_reductions, list) else []:
            if not isinstance(value, dict):
                continue
            source = typed_json_to_value(value.get("source"), RollSource)
            reset = enum_value(RestType, value.get("reset"))
            try:
                amount = max(0, int(value.get("amount")))
            except (TypeError, ValueError):
                continue
            if source is not None and reset is not None and amount:
                reductions.append(ActiveMaxHitPointReduction(amount, source, str(value.get("sourceName") or source.sourceId), reset))
        if sheet_id and reductions:
            loaded[sheet_id] = reductions
    return loaded


def _active_concentrations(raw: Any) -> dict[str, ActiveConcentration]:
    if not isinstance(raw, dict):
        return {}
    loaded: dict[str, ActiveConcentration] = {}
    for raw_sheet_id, value in raw.items():
        if not isinstance(value, dict):
            continue
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        spell_id = enum_value(SpellId, value.get("spellId"))
        if not sheet_id or spell_id is None:
            continue
        caster_id = sanitize_identifier(str(value.get("casterSheetId", sheet_id)))
        sources: list[ActiveConditionSource] = []
        for raw_source in value.get("conditionSources", []):
            if not isinstance(raw_source, dict):
                continue
            condition = enum_value(ConditionType, raw_source.get("condition"))
            source_spell = enum_value(SpellId, raw_source.get("spellId"))
            target_id = sanitize_identifier(str(raw_source.get("targetSheetId", "")))
            source_caster = sanitize_identifier(str(raw_source.get("casterSheetId", caster_id)))
            if condition is not None and source_spell is not None and target_id and source_caster:
                sources.append(ActiveConditionSource(target_id, condition, source_spell, source_caster, bool(raw_source.get("wasAlreadyActive", False))))
        active = ActiveConcentration(caster_id, spell_id, str(value.get("spellName") or enum_label(spell_id)), sources)
        if spell_id == SpellId.HUNTER_S_MARK and value.get("markedTargetId"):
            active.markedTargetId = sanitize_identifier(str(value["markedTargetId"]))
            hours = value.get("markHours")
            active.markHours = hours if type(hours) is int and 1 <= hours <= 24 else 1
            partial = value.get("markSpentSeconds")
            active.markSpentSeconds = partial if type(partial) is int and 0 <= partial < 3600 else 0
            active.canMoveMark = value.get("canMoveMark") is True
        if value.get("held") is not None:
            active.held = decode(value["held"], HeldSpell)
        if value.get("movementSpell") is not None:
            active.movementSpell = decode(value["movementSpell"], MovementSpell)
        if value.get("repeatedAttack") is not None:
            active.repeatedAttack = decode(value["repeatedAttack"], RepeatedAttack)
        if value.get("conjuredWeapon") is not None:
            active.conjuredWeapon = decode(value["conjuredWeapon"], ConjuredWeapon)
        if value.get("area") is not None:
            active.area = decode(value["area"], SustainedArea)
        if value.get("protection") is not None:
            active.protection = decode(value["protection"], TurnProtection)
        remaining = value.get("ritualActionsLeft")
        if type(remaining) is int and remaining > 0:
            active.ritualActionsLeft = remaining
            active.ritualTurn = value.get("ritualTurn")
        loaded[sheet_id] = active
    return loaded


def _active_effects(raw: Any, effect_type: type[Any]) -> dict[str, list[Any]]:
    if not isinstance(raw, dict):
        return {}
    loaded: dict[str, list[Any]] = {}
    for raw_sheet_id, raw_effects in raw.items():
        if not isinstance(raw_effects, list):
            continue
        sheet_id = sanitize_identifier(str(raw_sheet_id))
        effects = [
            effect
            for value in raw_effects
            if isinstance((effect := typed_json_to_value(value, effect_type)), effect_type)
            and effect.targetSheetId == sheet_id
        ]
        if sheet_id and effects:
            loaded[sheet_id] = effects
    return loaded


def save_room(room: Room, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(room_save_data(room), allow_nan=False).encode()
    backup = path.with_suffix(".legacy.json")
    if path.exists():
        previous = path.read_bytes()
        existing = json.loads(previous)
        version = existing.get("schemaVersion", 0)
        if version not in (0, SCHEMA_VERSION) or not isinstance(existing.get("tokens"), list):
            raise ValueError("Cannot overwrite an incompatible campaign")
        if version == 0 and not backup.exists():
            _atomic_write(backup, previous)
    _atomic_write(path, payload)


def _atomic_write(path: Path, payload: bytes) -> None:
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def room_save_data(room: Room) -> dict[str, Any]:
    return campaign_data(CampaignState.from_room(room))


def campaign_data(state: CampaignState) -> dict[str, Any]:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "runtime": encode(state.runtime),
        "party": typed_json_from_value(state.party) if state.party is not None else None,
        "roomId": state.id,
        "tokens": list(state.tokens),
        "fog": state.fog,
        "boardId": state.board_id,
        "resources": state.resource_uses,
        "activeConcentrations": active_concentrations_to_dict(state.active_concentrations),
        "suppressedConditions": {
            sheet_id: [enum_key(condition) for condition in conditions]
            for sheet_id, conditions in state.suppressed_conditions.items()
            if conditions
        },
        "ongoingEffects": {
            sheet_id: [typed_json_from_value(effect) for effect in effects]
            for sheet_id, effects in state.ongoing_effects.items()
            if effects
        },
        "scheduledEffects": {
            sheet_id: [typed_json_from_value(effect) for effect in effects]
            for sheet_id, effects in state.scheduled_effects.items()
            if effects
        },
        "maxHitPointIncreases": max_hit_point_increases_to_dict(state.max_hit_point_increases),
        "maxHitPointReductions": max_hit_point_reductions_to_dict(state.max_hit_point_reductions),
        "exhaustionLevels": state.exhaustion_levels,
    }


def token_to_dict(token: Token, *, saving: bool = False) -> dict[str, Any]:
    data = asdict(token)
    for key in ("armorPreference", "challengeRating", "npcStatSeed", "printedInitiative"):
        if not saving or data[key] is None:
            data.pop(key)
    if token.tradeOpen is None:
        data.pop("tradeOpen")
    data["kind"] = enum_key(token.kind)
    if data["lockedBy"] is None:
        data.pop("lockedBy")
    if data["avatarUrl"] is None:
        data.pop("avatarUrl")
    return data


def fog_to_dict(fog: FogState) -> dict[str, Any]:
    return {
        "hideMode": fog.hideMode,
        "brushSize": fog.brushSize,
        "revealedAreas": [asdict(area) for area in fog.revealedAreas],
    }


def max_hit_point_reductions_to_dict(
    reductions: dict[str, list[ActiveMaxHitPointReduction]],
) -> dict[str, Any]:
    return {
        sheet_id: [
            {
                "amount": reduction.amount,
                "source": typed_json_from_value(reduction.source),
                "sourceName": reduction.sourceName,
                "reset": enum_key(reduction.reset),
            }
            for reduction in sheet_reductions
        ]
        for sheet_id, sheet_reductions in reductions.items()
        if sheet_reductions
    }


def max_hit_point_increases_to_dict(
    increases: dict[str, list[ActiveMaxHitPointIncrease]],
) -> dict[str, Any]:
    return {
        sheet_id: [
            {
                "amount": increase.amount,
                "source": typed_json_from_value(increase.source),
                "sourceName": increase.sourceName,
            }
            for increase in sheet_increases
        ]
        for sheet_id, sheet_increases in increases.items()
        if sheet_increases
    }


def active_concentrations_to_dict(
    active_concentrations: dict[str, ActiveConcentration],
) -> dict[str, Any]:
    return {
        sheet_id: {
            "casterSheetId": concentration.casterSheetId,
            "spellId": enum_key(concentration.spellId),
            "spellName": concentration.spellName,
            **({"held": encode(concentration.held)} if concentration.held else {}),
            **({"movementSpell": encode(concentration.movementSpell)} if concentration.movementSpell else {}),
            **({"repeatedAttack": encode(concentration.repeatedAttack)} if concentration.repeatedAttack else {}),
            **({"conjuredWeapon": encode(concentration.conjuredWeapon)} if concentration.conjuredWeapon else {}),
            **({"area": encode(concentration.area)} if concentration.area else {}),
            **({"protection": encode(concentration.protection)} if concentration.protection else {}),
            **({"ritualActionsLeft": concentration.ritualActionsLeft, "ritualTurn": concentration.ritualTurn}
               if concentration.ritualActionsLeft else {}),
            **({"markedTargetId": concentration.markedTargetId, "markHours": concentration.markHours,
                "markSpentSeconds": concentration.markSpentSeconds, "canMoveMark": concentration.canMoveMark} if concentration.markedTargetId else {}),
            "conditionSources": [
                {
                    "targetSheetId": source.targetSheetId,
                    "condition": enum_key(source.condition),
                    "spellId": enum_key(source.spellId),
                    "casterSheetId": source.casterSheetId,
                    "wasAlreadyActive": source.wasAlreadyActive,
                }
                for source in concentration.conditionSources
            ],
        }
        for sheet_id, concentration in active_concentrations.items()
    }
