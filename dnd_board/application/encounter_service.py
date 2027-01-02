from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, replace
from time import time_ns
from enum import StrEnum
from typing import Any

from dnd_board.application.history import record_event
from dnd_board.application.initiative import advantage_features, opening_turns, revised_turns
from dnd_board.application.inspiration import offer_turn_award, single_die
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import (
    AbilityType, ActivationTiming, CharacterSheet, D20DisadvantageSource, D20TestType, RollModifierBreakdown,
    RollModifierEffectTarget, RollPayload, RollResolutionMode, TimeEconomy, TokenKind,
    ability_modifier, active_roll_modifier_breakdown, armor_training_disadvantage_sources, condition_d20_roll,
    d20_sources, enum_key, exhaustion_d20_modifier_breakdown, fear_roll_conditions, matching_circumstance, modifier_conditions,
)
from dnd_board.rules.encounter import (
    ActionCategory,
    ActivationKey,
    ActivationKind,
    ActiveActionActivation,
    ActivationAuthorization,
    EncounterParticipant,
    EncounterState,
    EncounterStatus,
    EncounterTransitionPhase,
    TurnBoundary,
    authorize_activation,
    adjust_participant_resource,
    complete_encounter_transition,
    participant_state_at_encounter_start,
    participant_state_with_capacities,
    spend_activation,
    start_encounter_state,
    synchronize_participant_capacities,
    transition_encounter,
)
from dnd_board.rules.shared.character_effects import character_allocation_value
from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ResolutionEventType, ongoing_effects_after_turn_boundary
from dnd_board.rules.shared.resources import ResourceId, ResourceRecoveryTrigger, ResourceUpdate


@dataclass(frozen=True)
class EncounterOperations:
    elapse_round: Callable[[Room], None]
    save: Callable[[Room], None]
    broadcast_sheets: Callable[[Room], Awaitable[None]]
    broadcast_room: Callable[[Room], Awaitable[None]]
    resolve_turn_boundary: Callable[[Room, CharacterSheet, ResolutionEventType], Awaitable[dict[str, Any]]]
    recover_resources: Callable[[Room, CharacterSheet, ResourceRecoveryTrigger], list[ResourceUpdate]]
    refresh: Callable[[Room, CharacterSheet], CharacterSheet] | None = None
    ice_save: Callable[[Room, CharacterSheet], Awaitable[dict[str, Any]]] | None = None
    burn: Callable[[Room, CharacterSheet], Awaitable[dict[str, Any]]] | None = None
    ground: Callable[[Room, CharacterSheet], Awaitable[dict[str, Any]]] | None = None
    escape_save: Callable[[Room, Player, CharacterSheet, str], Awaitable[dict[str, Any]]] | None = None
    finish_breath: Callable[[Room, CharacterSheet], bool] | None = None


class EncounterServiceError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def encounter_to_dict(encounter: EncounterState | None) -> dict[str, Any] | None:
    if encounter is None:
        return None
    by_id = {p.participantId: p.initiative for p in encounter.participants}
    shared = {s.mountId: by_id[s.participantId] for s in encounter.participantStates if s.controlling}
    return {
        "encounterId": encounter.encounterId,
        "participants": [
            {"participantId": participant.participantId,
             "initiative": shared.get(participant.participantId, participant.initiative),
             **({"independentInitiative": participant.initiative} if participant.participantId in shared else {})}
            for participant in encounter.participants
        ],
        "currentParticipantId": encounter.currentParticipantId,
        "currentIndex": encounter.currentIndex,
        **({"openingOrder": [key for key, _ in encounter.turn_slots()], "extraTurn": encounter.extraTurn}
           if encounter.openingTurns else {}),
        "round": encounter.round,
        "turnId": encounter.turnId,
        "status": encounter.status.value,
        "transitionBoundary": encounter.transitionBoundary.value if encounter.transitionBoundary is not None else None,
        "transitionPhase": encounter.transitionPhase.value if encounter.transitionPhase is not None else None,
        "participantStates": [
            {
                "participantId": participant.participantId,
                **({"kindling": dict(id=participant.kindling.id, location=participant.kindling.location,
                                    turns=participant.kindling.turns)} if participant.kindling else {}),
                **({"directedThisTurn": True} if participant.directedTurn == encounter.turnId else {}),
                **({"controlling": True} if participant.controlling else {}),
                **({"mountId": participant.mountId} if participant.mountId else {}),
                "attackHelp": [dict(id=h.id, target=h.target, allies=list(h.allies)) for h in participant.attackHelp],
                "checkHelp": [dict(id=h.id, target=h.target, label=h.label) for h in participant.checkHelp],
                "resources": [
                    {
                        "resource": enum_key(resource.resource),
                        "current": resource.current,
                        "maximum": resource.maximum,
                    }
                    for resource in participant.resources
                ],
                "allowances": [
                    {
                        "resource": enum_key(allowance.resource),
                        "amount": allowance.amount,
                        "sourceResource": enum_key(allowance.source.resource),
                        "sourceGrantIndex": allowance.source.grantIndex,
                        "allowedCategories": [category.value for category in allowance.allowedCategories],
                        "expires": allowance.expires.value,
                    }
                    for allowance in participant.allowances
                ],
                "activeActions": [
                    {
                        "key": {
                            "kind": action.key.kind.value,
                            "sourceId": action.key.sourceId,
                            "optionId": action.key.optionId,
                            **({"pactSlot": True} if action.key.pactSlot else {}),
                        },
                        "category": action.category.value,
                        "remainingParts": action.remainingParts,
                    }
                    for action in participant.activeActions
                ],
                "castLevelledSpell": participant.levelledCastTurn == encounter.turnId,
                "usedQuickenedSpell": participant.quickenedTurn == encounter.turnId,
                "interactionUsages": [
                    {
                        "resource": enum_key(usage.resource),
                        "scope": usage.scope.value,
                        "turnId": usage.turnId,
                        "round": usage.round,
                    }
                    for usage in participant.interactionUsages
                ],
            }
            for participant in encounter.participantStates
        ],
    }


def _initiative_sources(sheet: CharacterSheet, surprised: bool):
    from dnd_board.character_sheet import with_hidden

    def sources(operation: ModifierOperation):
        return [
            condition
            for calculation in (CalculationType.ABILITY_CHECK, CalculationType.INITIATIVE)
            for condition in modifier_conditions(
                with_hidden(sheet, fear_roll_conditions(sheet)), calculation, operation, ability=AbilityType.DEXTERITY,
                explicit_suppressions=sheet.suppressedConditions,
            )
        ]

    advantages = sources(ModifierOperation.ADVANTAGE)
    disadvantages = sources(ModifierOperation.DISADVANTAGE)
    other_sources = armor_training_disadvantage_sources(sheet, AbilityType.DEXTERITY)
    if surprised:
        other_sources.append(D20DisadvantageSource.SURPRISE)
    return advantages, disadvantages, other_sources, advantage_features(sheet)


def _initiative_roll(sheet: CharacterSheet, surprised: bool) -> RollPayload:
    advantages, disadvantages, other_sources, features = _initiative_sources(sheet, surprised)
    circumstance = matching_circumstance(sheet, D20TestType.INITIATIVE)
    positive, negative = d20_sources(bool(advantages or features), bool(disadvantages or other_sources), circumstance)
    breakdown = [RollModifierBreakdown("Initiative", sheet.initiativeBonus)]
    breakdown.extend(active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.INITIATIVE, AbilityType.DEXTERITY))
    breakdown.extend(exhaustion_d20_modifier_breakdown(sheet))
    dice, kept, die = condition_d20_roll(advantages, disadvantages, other_sources,
                                         extra_advantage=bool(features), circumstance=circumstance)
    return replace(
        single_die(sheet, "Initiative", 20, kept, sum(part.value for part in breakdown)),
        dice=dice, die=die, modifierBreakdown=breakdown, d20TestType=D20TestType.INITIATIVE,
        advantageConditions=advantages or None, disadvantageConditions=disadvantages or None,
        disadvantageSources=other_sources or None, circumstance=circumstance,
        d20Advantage=positive, d20Disadvantage=negative,
    )


def _group_initiative_inputs(sheet: CharacterSheet, surprised: bool):
    """Compare roll inputs before rolling even the first modifier die."""
    from dnd_board.rules.shared.character_effects import active_ongoing_modifiers
    from dnd_board.rules.shared.condition_effects import condition_modifiers

    calculation = CalculationType.INITIATIVE
    dex = AbilityType.DEXTERITY
    return (
        sheet.challengeRating, sheet.abilityScores, sheet.creatureTypes, sheet.initiativeBonus, sheet.exhaustionLevel,
        sheet.printedInitiative, _initiative_sources(sheet, surprised), matching_circumstance(sheet, D20TestType.INITIATIVE),
        condition_modifiers(sheet.conditions, calculation, ability=dex, explicit_suppressions=sheet.suppressedConditions),
        [effect for _, effect in active_ongoing_modifiers(sheet, calculation, ability=dex)],
    )


def _initiative_participants(
    participant_ids: Iterable[str], sheets: Iterable[CharacterSheet], surprised: frozenset[str],
    groups: dict[str, int],
) -> list[CharacterSheet]:
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    participants = tuple(participant_ids)
    if len(set(participants)) != len(participants):
        raise EncounterServiceError(400, "Duplicate initiative participant")
    for participant_id in participants:
        if participant_id not in sheets_by_id:
            raise EncounterServiceError(404, f"Participant not found: {participant_id}")

    if surprised.difference(participants):
        raise EncounterServiceError(400, "Surprise requires a selected participant")
    if set(groups).difference(participants):
        raise EncounterServiceError(400, "Groups require selected participants")
    inputs = {}
    for key, group in groups.items():
        sheet = sheets_by_id[key]
        if sheet.kind != TokenKind.ASSET or group < 1:
            raise EncounterServiceError(400, "Only NPCs can share a numbered Initiative group")
        values = _group_initiative_inputs(sheet, key in surprised)
        if inputs.setdefault(group, values) != values:
            raise EncounterServiceError(400, f"Group {group} has different stats or Initiative modifiers. Split the group or check surprise.")
    return [sheets_by_id[key] for key in participants]


def initiative_scores(
    participant_ids: Iterable[str], sheets: Iterable[CharacterSheet], *, surprised: frozenset[str] = frozenset(),
    groups: dict[str, int] | None = None,
) -> list[dict[str, int | str]]:
    """Preview fixed scores without rolling dice or consuming next-roll choices."""
    scores = []
    for sheet in _initiative_participants(participant_ids, sheets, surprised, groups or {}):
        advantages, disadvantages, other_sources, features = _initiative_sources(sheet, sheet.id in surprised)
        adjustment = 5 * (bool(advantages or features) - bool(disadvantages or other_sources))
        printed = sheet.printedInitiative
        if printed is None:
            base = 10 + ability_modifier(sheet.abilityScores.dexterity)
        else:
            # Preserve the printed score and any subsequent Dexterity change.
            base = printed.score + (sheet.initiativeBonus - printed.modifier)
        total = base + adjustment
        scores.append({"participantId": sheet.id, "total": total})
    return scores


def roll_initiatives(
    participant_ids: Iterable[str],
    sheets: Iterable[CharacterSheet],
    *,
    rolls: dict[str, RollPayload] | None = None,
    surprised: frozenset[str] = frozenset(),
    groups: dict[str, int] | None = None,
) -> list[dict[str, int | str]]:
    results: list[dict[str, int | str]] = []
    shared: dict[int, RollPayload] = {}
    for sheet in _initiative_participants(participant_ids, sheets, surprised, groups or {}):
        participant_id = sheet.id
        group = groups.get(sheet.id) if groups else None
        if group is None or group not in shared:
            roll = _initiative_roll(sheet, sheet.id in surprised)
            if group is not None:
                shared[group] = roll
        else:
            original = shared[group]
            roll = replace(
                original, sheetId=sheet.id, tokenId=sheet.tokenId, sourceLabel=sheet.name,
                source=replace(original.source, sourceId=sheet.id),
                circumstance=matching_circumstance(sheet, D20TestType.INITIATIVE),
            )
        if rolls is not None:
            rolls[participant_id] = roll
        results.append({
            "participantId": participant_id,
            "die": roll.total - roll.modifier,
            "modifier": roll.modifier,
            "total": roll.total,
        })
    return results


async def start_encounter(
    room: Room,
    player: Player,
    participants: Iterable[EncounterParticipant],
    sheets: Iterable[CharacterSheet],
    operations: EncounterOperations,
    opening_order: list[str] | None = None,
) -> EncounterState:
    _require_dm(player)
    if room.encounter is not None:
        raise EncounterServiceError(409, "Edit or end the current encounter before starting another")
    ordered = tuple(participants)
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    valid_participant_ids = set(sheets_by_id)
    if any(participant.participantId not in valid_participant_ids for participant in ordered):
        raise EncounterServiceError(400, "Encounter contains an unknown participant")
    try:
        encounter = start_encounter_state(_new_id("encounter"), _new_id("turn"), ordered)
        encounter = replace(encounter, openingTurns=opening_turns(ordered, sheets_by_id, opening_order))
    except ValueError as error:
        raise EncounterServiceError(400, str(error)) from error
    room.ground_hits.clear()
    room.active_casts.clear()
    room.encounter = replace(
        encounter,
        status=EncounterStatus.TRANSITIONING,
        transitionBoundary=TurnBoundary.START,
        transitionPhase=EncounterTransitionPhase.START_EFFECTS,
    )
    room.encounter = _synchronize_sheet_capacities(room.encounter, sheets_by_id.values())
    room.encounter = replace(
        room.encounter,
        participantStates=tuple(
            participant_state_at_encounter_start(
                participant,
                current=participant.participantId == room.encounter.currentParticipantId,
            )
            for participant in room.encounter.participantStates
        ),
    )
    if room.ground_oil:
        await operations.broadcast_sheets(room)
    operations.save(room)
    await operations.broadcast_room(room)
    return await resume_turn_transition(room, sheets_by_id.values(), operations)


async def update_encounter_order(
    room: Room,
    player: Player,
    participants: Iterable[EncounterParticipant],
    sheets: Iterable[CharacterSheet],
    operations: EncounterOperations,
) -> EncounterState:
    _require_dm(player)
    if room.encounter is None:
        raise EncounterServiceError(409, "No encounter is active")
    if room.encounter.status != EncounterStatus.ACTIVE:
        raise EncounterServiceError(409, "Finish changing turns before editing the encounter")
    ordered = tuple(participants)
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    valid_participant_ids = set(sheets_by_id)
    ids = [participant.participantId for participant in ordered]
    if not ids or len(ids) != len(set(ids)) or any(value not in valid_participant_ids for value in ids):
        raise EncounterServiceError(400, "Encounter participants are invalid")
    if room.encounter.currentParticipantId not in ids:
        return await advance_turn(
            room, player, room.encounter.turnId, sheets_by_id.values(), operations, pending_order=ordered,
        )
    _require_landings(room, (actor for actor in _directed_this_turn(room.encounter) if actor not in ids))
    room.encounter = _apply_order(room.encounter, ordered, sheets_by_id)
    operations.save(room)
    await operations.broadcast_room(room)
    return room.encounter


def _apply_order(
    prior: EncounterState,
    ordered: tuple[EncounterParticipant, ...],
    sheets_by_id: dict[str, CharacterSheet],
) -> EncounterState:
    ids = [entry.participantId for entry in ordered]
    current_id = prior.currentParticipantId
    current_was_removed = current_id not in ids
    turn_id = prior.turnId
    if current_was_removed:
        turn_id = _new_id("turn")
        # Finish the current turn in the old order before applying the DM's edits.
        # Keep the outgoing actor just long enough to detect a round boundary.
        retained = set(ids) | {current_id}
        queue = tuple(entry for entry in prior.participants if entry.participantId in retained)
        if len(queue) > 1:
            filtered = replace(
                prior,
                participants=queue,
                openingTurns=revised_turns(prior.participants, prior.openingTurns, queue),
                participantStates=tuple(
                    replace(state, controlling=False) if state.participantId == current_id else state
                    for state in prior.participantStates if state.participantId in retained
                ),
                currentIndex=next(i for i, entry in enumerate(queue) if entry.participantId == current_id),
            )
            prior = transition_encounter(filtered, turn_id)
            current_id = prior.currentParticipantId
        else:
            # A wholly new roster starts at the DM's first entry in the current round.
            current_id = ids[0]
    current_index = ids.index(current_id)
    previous_states = {entry.participantId: entry for entry in prior.participantStates}
    rebuilt = start_encounter_state(prior.encounterId, turn_id, ordered)
    rebuilt = _synchronize_sheet_capacities(rebuilt, sheets_by_id.values())
    states = []
    for entry in rebuilt.participantStates:
        previous = previous_states.get(entry.participantId)
        if previous is not None:
            previous = participant_state_with_capacities(
                previous,
                _sheet_capacities(
                    sheets_by_id[entry.participantId], sheets_by_id.values()
                ),
            )
            states.append(replace(
                previous,
                passengerId=previous.passengerId if previous.passengerId in ids else None,
                mountId=previous.mountId if previous.mountId in ids else None,
                controlling=previous.controlling and previous.mountId in ids,
                healingBlockedNextTurn=tuple(t for t in previous.healingBlockedNextTurn if t in ids),
                healingBlockedThisTurn=tuple(t for t in previous.healingBlockedThisTurn if t in ids),
                checkHelp=tuple(h for h in previous.checkHelp if h.target in ids),
                attackHelp=tuple(replace(h, allies=tuple(a for a in h.allies if a in ids))
                                 for h in previous.attackHelp if h.target in ids),
            ))
        elif entry.participantId == ids[current_index]:
            states.append(participant_state_at_encounter_start(entry, current=True))
        else:
            states.append(participant_state_at_encounter_start(entry, current=False))
    return replace(
        rebuilt,
        currentIndex=current_index,
        openingTurns=revised_turns(prior.participants, prior.openingTurns, ordered),
        extraTurn=prior.extraTurn and prior.currentParticipantId == current_id,
        round=prior.round,
        participantStates=tuple(states),
        status=(
            EncounterStatus.TRANSITIONING
            if current_was_removed
            else prior.status
        ),
        transitionBoundary=TurnBoundary.START if current_was_removed else None,
        transitionPhase=(
            EncounterTransitionPhase.START_EFFECTS
            if current_was_removed
            else None
        ),
        turnId=turn_id,
    )


def _directed_this_turn(encounter: EncounterState) -> list[str]:
    # Dismounting ends command authority immediately, but the mount still
    # finishes its turn. Include every mount used this turn in roster order.
    return [s.participantId for s in encounter.participantStates if s.directedTurn == encounter.turnId]


def _require_landings(room: Room, ending: Iterable[str]) -> None:
    for actor in ending:
        wind = room.weather.get(actor)
        if wind and wind.strongWind and wind.aloft:
            raise EncounterServiceError(409, "Strong Wind · confirm landing on the sheet or resolve the fall first")


class EscapeRoute(StrEnum):
    FLED = "fled"
    BLOCKED = "blocked"
    ADJUDICATED = "adjudicated"


def confirm_escape(room, player, sheet, route):
    if not sheet or not sheet.compulsoryDash:
        if route is not None:
            raise EncounterServiceError(409, "The compulsory movement changed")
        return
    if route is None:
        raise EncounterServiceError(409, "Dash and flee by the safest route or ask the DM to confirm an exception")
    if route == EscapeRoute.FLED:
        if not sheet.dashes or not sheet.traveled:
            raise EncounterServiceError(409, "Record Dash and movement before confirming the route")
        outcome = "Dashed and fled by the safest route"
    else:
        if player.player_key != "dm":
            raise EncounterServiceError(403, "Only the DM can adjudicate an exception")
        outcome = "Nowhere to move" if route == EscapeRoute.BLOCKED else "DM resolved conflicting or prevented movement"
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · {outcome}")


async def advance_turn(
    room: Room,
    player: Player,
    turn_id: str,
    sheets: Iterable[CharacterSheet],
    operations: EncounterOperations,
    *,
    pending_order: tuple[EncounterParticipant, ...] | None = None,
    escape_route: EscapeRoute | None = None,
    escape_cast: str | None = None,
    escape_sight: bool | None = None,
) -> EncounterState:
    encounter = room.encounter
    if encounter is None:
        raise EncounterServiceError(409, "No encounter is active")
    if encounter.turnId != turn_id:
        raise EncounterServiceError(409, "That turn has already ended")
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    current = sheets_by_id.get(encounter.currentParticipantId)
    if player.player_key != "dm" and (current is None or current.owner != player.player_key):
        raise EncounterServiceError(403, "Only the current character's owner or the DM can end this turn")
    unresolved_rolls = any(
        roll.resolution != RollResolutionMode.NONE or roll.pendingEffect is not None
        for roll in room.pending_rolls.values()
    )
    if room.pending_save or room.pending_inspiration or room.pending_resolution_prompts or room.pending_effect_executions or unresolved_rolls:
        raise EncounterServiceError(409, "Finish the pending resolution before ending the turn")

    ending = [encounter.currentParticipantId, *_directed_this_turn(encounter)]
    _require_landings(room, ending)
    # Removing the current combatant is a DM correction, not ordinary turn completion.
    if pending_order is None:
        confirm_escape(room, player, current, escape_route)
        expected = current.escapeCast if current else None
        if expected != escape_cast or (escape_sight is None) != (expected is None):
            raise EncounterServiceError(409, "Check the current casting and confirm line of sight")
    missed_ritual = False
    for actor in ending:
        active = room.active_concentrations.get(actor)
        if active and active.ritualActionsLeft and active.ritualTurn != turn_id:
            # A pending ritual has no applied effects to unwind.
            del room.active_concentrations[actor]
            record_event(room, player, actor, "ritual",
                         f"{active.spellName} failed · missed Magic action")
            missed_ritual = True

    room.encounter = replace(
        encounter,
        status=EncounterStatus.TRANSITIONING,
        transitionBoundary=TurnBoundary.END,
        pendingOrder=pending_order,
        transitionPhase=EncounterTransitionPhase.END_EFFECTS,
    )
    operations.save(room)
    if missed_ritual:
        await operations.broadcast_sheets(room)
    await operations.broadcast_room(room)
    if escape_cast and escape_sight is False:
        # Enter the transition before pausing so decisions resume at END_EFFECTS.
        await operations.escape_save(room, player, current, escape_cast)
        await operations.broadcast_sheets(room)
        if operations.refresh:
            sheets_by_id[current.id] = operations.refresh(room, current)
    return await resume_turn_transition(room, sheets_by_id.values(), operations)


async def resume_turn_transition(
    room: Room,
    sheets: Iterable[CharacterSheet],
    operations: EncounterOperations,
) -> EncounterState:
    encounter = room.encounter
    if encounter is None or encounter.status != EncounterStatus.TRANSITIONING:
        if encounter is None:
            raise EncounterServiceError(409, "No encounter is active")
        return encounter
    if room.pending_save or room.inspiration_awards or room.pending_inspiration or room.pending_resolution_prompts or room.pending_effect_executions:
        return encounter
    sheets_by_id = {sheet.id: sheet for sheet in sheets}

    if encounter.transitionPhase == EncounterTransitionPhase.END_EFFECTS:
        room.encounter = replace(encounter, transitionPhase=EncounterTransitionPhase.END_HAZARDS)
        operations.save(room)
        participant = sheets_by_id.get(encounter.boundaryActor)
        if participant is not None:
            if encounter.boundaryMount and operations.refresh:
                participant = operations.refresh(room, participant)
            operations.recover_resources(room, participant, ResourceRecoveryTrigger.TURN_ENDED)
            result = await operations.resolve_turn_boundary(room, participant, ResolutionEventType.TURN_ENDED)
            if "prompt" in result or "inspiration" in result or "saveChoice" in result:
                return room.encounter
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.END_HAZARDS:
        # Resume after the hit if a Concentration choice interrupts this boundary.
        room.encounter = replace(encounter, transitionPhase=EncounterTransitionPhase.ADVANCE)
        actor = sheets_by_id.get(encounter.boundaryActor)
        if room.ground_oil and actor and operations.ground and operations.refresh:
            result = await operations.ground(room, operations.refresh(room, actor))
            if "prompt" in result or "inspiration" in result or "saveChoice" in result:
                return room.encounter
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.ADVANCE:
        actor = encounter.boundaryActor
        if actor in room.breathing and actor in sheets_by_id and operations.finish_breath and operations.refresh:
            participant = operations.refresh(room, sheets_by_id[actor])
            if operations.finish_breath(room, participant):
                sheets_by_id[actor] = operations.refresh(room, participant)
                await operations.broadcast_sheets(room)
        _reconcile_turn_durations(room, actor, TurnBoundary.END)
        mounts = _directed_this_turn(encounter)
        index = mounts.index(encounter.boundaryMount) + 1 if encounter.boundaryMount in mounts else 0
        if index < len(mounts):
            room.encounter = replace(encounter, boundaryMount=mounts[index], transitionPhase=EncounterTransitionPhase.END_EFFECTS)
            return await resume_turn_transition(room, sheets_by_id.values(), operations)
        if room.ground_oil or room.ground_hits:
            from dnd_board.application.ground_oil import finish_turn
            finish_turn(room, encounter, mounts)
            await operations.broadcast_sheets(room)
        encounter = replace(encounter, boundaryMount=None)
        encounter = _synchronize_sheet_capacities(encounter, sheets_by_id.values())
        room.encounter = (
            _apply_order(encounter, encounter.pendingOrder, sheets_by_id)
            if encounter.pendingOrder is not None
            else transition_encounter(encounter, _new_id("turn"))
        )
        if room.encounter.round > encounter.round:
            operations.elapse_round(room)
            await operations.broadcast_sheets(room)
        operations.save(room)
        await operations.broadcast_room(room)
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.START_EFFECTS:
        room.encounter = replace(encounter, transitionPhase=EncounterTransitionPhase.START_TRIGGERS)
        ticking = [key for key, item in room.coatings.items() if item.anchor == encounter.boundaryActor]
        for target_id in ticking:
            coating = room.coatings[target_id]
            if coating.turns <= 1:
                del room.coatings[target_id]
            else:
                room.coatings[target_id] = replace(coating, turns=coating.turns - 1)
            if target_id in sheets_by_id:
                sheets_by_id[target_id] = replace(sheets_by_id[target_id], coating=room.coatings.get(target_id))
        if ticking and operations.broadcast_sheets:
            await operations.broadcast_sheets(room)
        participant = sheets_by_id.get(encounter.boundaryActor)
        if participant is not None and offer_turn_award(room, participant):
            return room.encounter
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.START_TRIGGERS:
        from dnd_board.application.protections import start_turn

        participant = sheets_by_id.get(encounter.boundaryActor)
        if participant and start_turn(room, participant, encounter.turnId):
            await operations.broadcast_sheets(room)
        if room.protection_choice:
            return encounter
        if participant and operations.refresh:
            participant = operations.refresh(room, participant)
        room.encounter = replace(encounter, transitionPhase=EncounterTransitionPhase.START_HAZARDS)
        operations.save(room)
        if participant is not None:
            operations.recover_resources(room, participant, ResourceRecoveryTrigger.TURN_STARTED)
            result = await operations.resolve_turn_boundary(room, participant, ResolutionEventType.TURN_STARTED)
            if "prompt" in result or "inspiration" in result or "saveChoice" in result:
                return room.encounter
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.START_HAZARDS:
        # A concentration prompt can suspend damage. Resume after this hazard.
        room.encounter = replace(encounter, transitionPhase=EncounterTransitionPhase.START_ICE)
        actor = encounter.boundaryActor
        if actor in room.burning and actor in sheets_by_id and operations.burn and operations.refresh:
            participant = operations.refresh(room, sheets_by_id[actor])
            result = await operations.burn(room, participant)
            if "prompt" in result or "inspiration" in result or "saveChoice" in result:
                return room.encounter
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.START_ICE:
        room.encounter = replace(encounter, transitionPhase=EncounterTransitionPhase.COMPLETE)
        actor = encounter.boundaryActor
        if actor in room.ice and room.ice[actor].present and actor in sheets_by_id and operations.ice_save and operations.refresh:
            participant = operations.refresh(room, sheets_by_id[actor])
            result = await operations.ice_save(room, participant)
            if {"prompt", "inspiration", "saveChoice"} & result.keys():
                return room.encounter
        encounter = room.encounter

    if encounter is not None and encounter.transitionPhase == EncounterTransitionPhase.COMPLETE:
        _reconcile_turn_durations(room, encounter.boundaryActor, TurnBoundary.START)
        mount = encounter.controlled_mount(encounter.currentParticipantId)
        if mount and not encounter.boundaryMount:
            room.encounter = replace(encounter, boundaryMount=mount, transitionPhase=EncounterTransitionPhase.START_EFFECTS)
            return await resume_turn_transition(room, sheets_by_id.values(), operations)
        room.encounter = complete_encounter_transition(replace(encounter, boundaryMount=None))
        operations.save(room)
        await operations.broadcast_room(room)
    return room.encounter


async def end_encounter(
    room: Room,
    player: Player,
    operations: EncounterOperations,
) -> None:
    _require_dm(player)
    if room.encounter is None:
        raise EncounterServiceError(409, "No encounter is active")
    if room.pending_save or room.pending_inspiration or room.pending_resolution_prompts or room.pending_effect_executions:
        raise EncounterServiceError(409, "Finish the pending resolution before ending the encounter")
    room.ground_hits.clear()
    room.encounter = None
    for patch in room.ground_oil.values():
        # A later encounter has its own clock. The table tracks elapsed seconds.
        patch.anchor = patch.litTurn = None
        patch.revision = _new_id("oil")
    if room.ground_oil:
        await operations.broadcast_sheets(room)
    operations.save(room)
    await operations.broadcast_room(room)


async def adjust_encounter_resource(
    room: Room,
    player: Player,
    participant_id: str,
    resource_id: ResourceId,
    current: int,
    operations: EncounterOperations,
) -> EncounterState:
    _require_dm(player)
    if room.encounter is None:
        raise EncounterServiceError(409, "No encounter is active")
    try:
        room.encounter = adjust_participant_resource(
            room.encounter, participant_id, resource_id, current
        )
    except ValueError as error:
        raise EncounterServiceError(400, str(error)) from error
    operations.save(room)
    await operations.broadcast_room(room)
    return room.encounter


def authorize_action(
    room: Room,
    participant_id: str,
    activation: TimeEconomy | None,
    category: ActionCategory,
    turn_id: str | None = None,
    *,
    timing: ActivationTiming = ActivationTiming.UNRESTRICTED,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
    fired_weapon: str | None = None,
    resolution_response: bool = False,
    sheet: CharacterSheet | None = None,
    participant_sheets: Iterable[CharacterSheet] = (),
) -> ActivationAuthorization:
    if room.encounter is not None and not any(
        participant.participantId == participant_id
        for participant in room.encounter.participants
    ):
        return ActivationAuthorization(False, "This character is not participating in the encounter")
    if room.encounter is not None and sheet is not None:
        room.encounter = synchronize_participant_capacities(
            room.encounter,
            participant_id,
            _sheet_capacities(sheet, participant_sheets),
        )
    if room.encounter is not None:
        if turn_id is None:
            return ActivationAuthorization(False, "Refresh the sheet before acting in this encounter")
        if room.encounter.turnId != turn_id:
            return ActivationAuthorization(False, "That turn has already ended")
    if room.encounter is None and activation_key is not None:
        cast = next((part for part in room.active_casts.get(participant_id, []) if part.key == activation_key), None)
        if cast:
            if part_id not in cast.remainingPartIds:
                return ActivationAuthorization(False, "This part of the spell has already been rolled")
            return ActivationAuthorization(True, activeAction=cast, category=category, partId=part_id)
    return authorize_activation(
        room.encounter,
        participant_id,
        activation,
        category,
        timing=timing,
        activation_key=activation_key,
        part_id=part_id,
        fired_weapon=fired_weapon,
        resolution_response=resolution_response,
    )


def commit_action_authorization(
    room: Room,
    participant_id: str,
    authorization: ActivationAuthorization,
    activation_instances: int = 1,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
) -> None:
    if room.encounter is None:
        if activation_instances > 1 and activation_key is not None and activation_key.kind in (
            ActivationKind.SPELL, ActivationKind.STRIKE_SEQUENCE,
        ):
            cast = authorization.activeAction
            parts = cast.remainingPartIds if cast else range(activation_instances)
            remaining = tuple(i for i in parts if i != part_id)
            casts = [entry for entry in room.active_casts.get(participant_id, []) if entry.key != activation_key]
            if remaining:
                casts.append(ActiveActionActivation(activation_key, authorization.category, remaining))
            if casts:
                room.active_casts[participant_id] = casts
            else:
                room.active_casts.pop(participant_id, None)
        return
    if authorization.resource is None and authorization.activeAction is None:
        return
    room.encounter = spend_activation(
        room.encounter,
        participant_id,
        authorization,
        activation_instances,
        activation_key,
        part_id,
    )


def _require_dm(player: Player) -> None:
    if player.player_key != "dm":
        raise EncounterServiceError(403, "Only the DM can manage encounters")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{time_ns()}"


def _reconcile_turn_durations(
    room: Room,
    participant_id: str,
    boundary: TurnBoundary,
) -> None:
    for target_id, effects in list(room.ongoing_effects.items()):
        remaining = ongoing_effects_after_turn_boundary(
            effects,
            participant_id,
            boundary,
            room.encounter.turnId if room.encounter is not None else None,
        )
        if remaining:
            room.ongoing_effects[target_id] = remaining
        else:
            room.ongoing_effects.pop(target_id, None)


def _sheet_capacities(
    sheet: CharacterSheet,
    participant_sheets: Iterable[CharacterSheet] = (),
) -> dict[ResourceId, int]:
    return {
        ResourceId.ACTION: character_allocation_value(
            sheet,
            CalculationType.ACTION_CAPACITY,
            participant_sheets=participant_sheets,
        ),
        ResourceId.BONUS_ACTION: character_allocation_value(
            sheet,
            CalculationType.BONUS_ACTION_CAPACITY,
            participant_sheets=participant_sheets,
        ),
        ResourceId.REACTION: character_allocation_value(
            sheet,
            CalculationType.REACTION_CAPACITY,
            participant_sheets=participant_sheets,
        ),
    }


def _synchronize_sheet_capacities(
    encounter: EncounterState,
    sheets: Iterable[CharacterSheet],
) -> EncounterState:
    all_sheets = tuple(sheets)
    for sheet in all_sheets:
        if sheet.id in {participant.participantId for participant in encounter.participants}:
            encounter = synchronize_participant_capacities(
                encounter,
                sheet.id,
                _sheet_capacities(sheet, all_sheets),
            )
    return encounter
