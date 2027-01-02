"""Movement allowances and ordinary departures, SRD 5.2.1 pp. 14–15, 180–181, 185, 188."""
from dataclasses import dataclass, replace
from enum import StrEnum

from dnd_board.application import falling, ice
from dnd_board.rules.weather import record_flight
from dnd_board.application.action_service import ActionOperations, ActionServiceError, assert_activation_allowed, assisted_check, finish_test
from dnd_board.application.character_state_service import update_condition_state
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.held_movement import Holds, Transport
from dnd_board.application.history import record_event
from dnd_board.application.occupied import Passage, Space
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import (
    TokenKind, RollPayload, ability_modifier, thief_level_three, AbilityType, CharacterSheet, ConditionType, MovementAction, MovementRate, SkillType, SpeedMode, SpellId, TimeEconomy,
    condition_adjusted_speed_for_exhaustion, condition_immunity_blocks, static_owner_modifier_applies,
)
from dnd_board.rules.equipment import WornJump, worn_benefit
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.shared.condition_effects import condition_definition, incapacitating_conditions
from dnd_board.rules.encounter import UsageScope, interaction_usage_allowed, record_interaction_usage
from dnd_board.rules.encounter import ActionCategory, EncounterParticipantState, EncounterState, EncounterStatus, participant_state, replace_participant_state


class Departure(StrEnum):
    OWN = "own"
    TELEPORT = "teleport"
    DISPLACED = "displaced"


def actors(encounter: EncounterState | None) -> set[str]:
    return {p.participantId for p in encounter.participantStates if p.dashes or p.disengaged or p.movementSpent} if encounter else set()


def project_jumps(sheet: CharacterSheet, encounter: EncounterState | None):
    # Apply an equipment floor before independent condition and load adjustments.
    grants = {}
    for item in sheet.equipment:
        rule, _ = worn_benefit(sheet.id, sheet.equipment, item)
        if isinstance(rule, WornJump):
            sheet.speed = max(sheet.speed, rule.minimumSpeed)
            grants[rule.jump.source] = rule.jump
    if not encounter or encounter.status != EncounterStatus.ACTIVE or sheet.id != encounter.currentParticipantId:
        return
    for condition in sheet.conditions:
        definition = condition_definition(condition)
        if definition and definition.fixedJump and condition not in sheet.suppressedConditions:
            grants[definition.fixedJump.source] = definition.fixedJump
    sheet.fixedJumps = tuple(
        replace(grant, available=interaction_usage_allowed(encounter, sheet.id, grant.source, UsageScope.ONCE_ON_OWN_TURN))
        for grant in grants.values()
    )


def project(sheet: CharacterSheet, encounter: EncounterState | None) -> None:
    sheet.specialSpeeds = [
        MovementRate(rate.mode, max(0, condition_adjusted_speed_for_exhaustion(
            rate.feet, sheet.conditions, sheet.exhaustionLevel, sheet.ongoingEffects, sheet.suppressedConditions,
        )))
        for rate in sheet.specialSpeeds if rate.mode != SpeedMode.SPEED
    ]
    if encounter and encounter.status == EncounterStatus.ACTIVE and sheet.id == encounter.currentParticipantId:
        grants = [feature.mechanics.surfaceTravel for feature in sheet.features
                  if feature.mechanics and feature.mechanics.surfaceTravel
                  and static_owner_modifier_applies(sheet, feature.mechanics.surfaceTravel.predicates)]
        sheet.surfaceSteps = tuple(step.value for step in (Step.VERTICAL, Step.LIQUID)
                                   if any(getattr(grant, step.value) for grant in grants))
    if sheet.id in actors(encounter):
        state = participant_state(encounter, sheet.id)
        sheet.movementSpent = state.movementSpent
        sheet.traveled = state.traveled
        sheet.dashes = state.dashes
        sheet.disengaged = state.disengaged
        sheet.jumpMultiplier = state.jumpMultiplier
        sheet.passengerId = state.passengerId
    if encounter:
        sheet.travelingWith = next((p.participantId for p in encounter.participantStates
                                    if p.passengerId == sheet.id), None)


def project_flight(sheet: CharacterSheet) -> None:
    active = set(sheet.conditions) - set(sheet.suppressedConditions)
    if active.intersection(incapacitating_conditions):
        sheet.flightLoss = "Incapacitated"
    elif ConditionType.PRONE in active:
        sheet.flightLoss = "Prone"
    elif any(rate.mode == SpeedMode.FLY and not rate.feet for rate in sheet.specialSpeeds):
        sheet.flightLoss = "Fly Speed 0"


def departure_provokes(sheet: CharacterSheet, departure: Departure, visible: bool, leaves: bool) -> bool:
    return leaves and visible and departure == Departure.OWN and not sheet.disengaged


async def take(room: Room, player: Player, sheet: CharacterSheet, turn: str, action: MovementAction,
               bonus: bool, mode: SpeedMode | None, operations: ActionOperations, *, directed=False):
    if not room.encounter:
        raise ActionServiceError(409, "Start initiative to track movement actions")
    if bonus and action not in sheet.bonusMovementActions:
        raise ActionServiceError(409, "No Bonus Action permission for this action")
    if action == MovementAction.DISENGAGE and mode is not None:
        raise ActionServiceError(400, "Disengage does not choose a speed")
    rate = current_rate(sheet, mode)
    label = action.value.capitalize()
    cost = TimeEconomy.BONUS_ACTION if bonus else TimeEconomy.ACTION
    authorization = await assert_activation_allowed(
        room, sheet, player, cost, label, label, operations, ActionCategory.MOUNT if directed else ActionCategory.OTHER, turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state, outcome = apply(participant_state(room.encounter, sheet.id), action, rate)
    room.encounter = replace_participant_state(room.encounter, state)
    payment = "Bonus Action" if bonus else "Action"
    record_event(room, player, sheet.id, action.value, f"{sheet.name} · {label} ({payment}) · {outcome}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "extraMovement": sum(r.feet for r in state.dashes),
            "disengaged": state.disengaged}


def current_rate(sheet: CharacterSheet, mode: SpeedMode | None) -> MovementRate:
    rate = MovementRate(SpeedMode.SPEED, max(0, sheet.speed))
    if mode and mode != SpeedMode.SPEED:
        rate = next((r for r in sheet.specialSpeeds if r.mode == mode), None)
        if rate is None:
            raise ActionServiceError(400, "This creature lacks that speed")
    return rate


def apply(state: EncounterParticipantState, action: MovementAction, rate: MovementRate) -> tuple[EncounterParticipantState, str]:
    if action == MovementAction.DASH:
        state = replace(state, dashes=(*state.dashes, rate))
        outcome = f"+{rate.feet} ft this turn ({rate.mode.value})"
    else:
        state = replace(state, disengaged=True)
        outcome = "movement no longer provokes Opportunity Attacks this turn"
    return state, outcome


class Step(StrEnum):
    VERTICAL = "vertical"
    LIQUID = "liquid"
    HIGH = "high"
    LONG = "long"
    DROP = "drop"
    STAND = "stand"
    CRAWL = "crawl"
    CLIMB = "climb"
    SWIM = "swim"
    MOVE = "move"
    CORRECT = "correct"


class SurfaceEnd(StrEnum):
    SUPPORTED = "supported"
    ENTER = "enter"
    INTERRUPTED = "interrupted"
    FALL = "fall"


@dataclass(frozen=True)
class SurfaceStop:
    end: SurfaceEnd | None = None
    feet: int | None = None
    entry: falling.Entry | None = None

    def describe(self, sheet, step, encounter):
        if step.value not in sheet.surfaceSteps or encounter.currentParticipantId != sheet.id:
            raise ActionServiceError(409, "Check surface travel permission, equipment and turn")
        if self.end == SurfaceEnd.FALL:
            if self.feet is None or self.entry is None:
                raise ActionServiceError(400, "Confirm fall distance and landing")
            return falling.plan(sheet, self.feet, self.entry, False, False, encounter)
        if self.feet is not None or self.entry is not None:
            raise ActionServiceError(400, "Only a fall has a landing")
        if self.end == SurfaceEnd.SUPPORTED:
            return "finish with support"
        if self.end == SurfaceEnd.ENTER and step == Step.LIQUID:
            return "enter liquid at surface level · check submersion and hazards"
        if self.end == SurfaceEnd.INTERRUPTED:
            return "interrupted · resolve support or falling before continuing"
        raise ActionServiceError(400, "Confirm where surface travel ends")


def compelled_by(room, actor, condition):
    return any(active.movementSpell and active.movementSpell.compelledCondition == condition
               and any(source.targetSheetId == actor and source.condition == condition
                       for source in active.conditionSources)
               for active in room.active_concentrations.values())


def is_prone(sheet: CharacterSheet) -> bool:
    return ConditionType.PRONE in sheet.conditions and ConditionType.PRONE not in sheet.suppressedConditions


def laughter_blocks_standing(room: Room, actor: str) -> bool:
    return any(active.spellId == SpellId.TASHA_S_HIDEOUS_LAUGHTER and any(
        source.targetSheetId == actor and source.condition == ConditionType.PRONE
        for source in active.conditionSources
    ) for active in room.active_concentrations.values())


class Approach(StrEnum):
    STANDING = "standing"
    FRESH = "fresh"
    PAID = "paid"


@dataclass(frozen=True)
class Jump:
    approach: Approach = Approach.STANDING
    dexterity: bool = False
    landing: bool = False
    vault: bool = False
    height_inches: int = 0
    source: ResourceId | None = None

    def describe(self, sheet: CharacterSheet, step: Step, feet: int, check_only: bool) -> tuple[str, int, int]:
        high = step == Step.HIGH
        if (high and (self.landing or check_only) or self.landing and check_only
                or self.vault and not check_only
                or self.height_inches < 0 or self.height_inches and not high):
            raise ActionServiceError(400, "Check jump options")
        base = feet
        if self.source:
            grant = next((g for g in sheet.fixedJumps if g.source == self.source), None)
            if not grant or not grant.available:
                raise ActionServiceError(409, "Check the current jump source and its use this turn")
            if self.dexterity or self.approach != Approach.STANDING:
                raise ActionServiceError(400, "Record any approach separately for a fixed jump")
            limit = grant.distance * sheet.jumpMultiplier
            base = grant.cost
            detail = f"{grant.source.value} · once this turn · base cost {base} ft"
        else:
            if self.dexterity and not thief_level_three(sheet.classes):
                raise ActionServiceError(409, "Jumper requires Thief level 3")
            if self.approach == Approach.PAID and sheet.movementSpent < 10:
                raise ActionServiceError(409, "Record the approach first")
            score = sheet.abilityScores.dexterity if self.dexterity else sheet.abilityScores.strength
            limit = max(0, 3 + ability_modifier(score)) if high else score
            limit *= sheet.jumpMultiplier
            if self.approach == Approach.STANDING:
                limit //= 2
            approach = {Approach.STANDING: "standing", Approach.FRESH: "add 10 ft on foot",
                        Approach.PAID: "confirmed prior 10 ft" + (" on foot" if high else "")}[self.approach]
            detail = approach + " · " + ("Dexterity" if self.dexterity else "Strength")
        if feet > limit:
            raise ActionServiceError(409, "Beyond the selected jump distance")
        label = f"{step.value.capitalize()} Jump {feet} ft · {detail} limit {limit} ft"
        if self.height_inches:
            label += f" · height {self.height_inches} in · reach {feet + self.height_inches // 8} ft"
        if self.landing:
            label += " · Difficult Terrain landing · DC 10 Dexterity (Acrobatics) or Prone"
        if check_only:
            label += f" · obstacle up to {feet / 4:g} ft · DC 10 Strength (Athletics) check only"
            if self.vault:
                label += " · Pole vault (Advantage)"
        return label, base, 10 if self.approach == Approach.FRESH else 0


def commit_travel(room, actor, total, source, step=None):
    state = participant_state(room.encounter, actor)
    # Reducing a total may undo the only segment. Standing and mounting also cost movement.
    if step == Step.CORRECT:
        traveled = state.traveled and total >= state.movementSpent
    else:
        traveled = state.traveled or step not in (Step.STAND, Step.DROP)
    room.encounter = replace_participant_state(room.encounter, replace(state, movementSpent=total, traveled=traveled))
    if source:
        room.encounter = record_interaction_usage(room.encounter, actor, source, UsageScope.ONCE_ON_OWN_TURN)


def land(room: Room, payload: RollPayload, operations: ActionOperations):
    # Pending choices block other writes. Charge only the final kept landing check.
    sheet = next(s for s in operations.all_sheets(room) if s.id == payload.sheetId)
    commit_travel(room, sheet.id, payload.jumpLandingSpent, payload.jumpSource)
    if not payload.testSucceeded:
        if condition_immunity_blocks(sheet, ConditionType.PRONE):
            payload.label += " · immune to Prone"
        else:
            update_condition_state(room, sheet, ConditionType.PRONE, True, operations.state_persistence)
            payload.label += " · landed Prone"


def plan(room: Room, player: Player, sheet: CharacterSheet, turn: str, step: Step, spent: int,
         feet: int, mode: SpeedMode, difficult: bool, drag: bool, check_only: bool, jump: Jump, space: Space = Space(),
         slippery: bool | None = None, transport: Transport = Transport(), stop: SurfaceStop = SurfaceStop()) -> tuple[str, int]:
    encounter = room.encounter
    if (not encounter or encounter.status != EncounterStatus.ACTIVE or encounter.turnId != turn
            or sheet.id not in (encounter.currentParticipantId, encounter.controlled_mount(encounter.currentParticipantId))
            or spent != sheet.movementSpent):
        raise ActionServiceError(409, "Check the current turn and movement spent")
    if sheet.flurry and sheet.flurry.strike > 1 and step != Step.CORRECT:
        raise ActionServiceError(409, "Finish or end Flurry of Blows before moving")
    # Older clients submit a matching special speed through Move.
    if step == Step.MOVE and mode in (SpeedMode.CLIMB, SpeedMode.SWIM):
        step = Step(mode.value)
    surface = step in (Step.VERTICAL, Step.LIQUID)
    if not surface and stop != SurfaceStop():
        raise ActionServiceError(400, "Choose surface travel for this ending")
    ending = stop.describe(sheet, step, encounter) if surface else ""
    traversal = step in (Step.CLIMB, Step.SWIM)
    jumping = step in (Step.HIGH, Step.LONG)
    moving = surface or jumping or traversal or step in (Step.MOVE, Step.CRAWL)
    if transport.label and (not moving or drag or space.mover and transport.mover != space.mover.upper()):
        raise ActionServiceError(400, "Check transport and mover size")
    if (feet < 0 or (moving and not feet) or (not moving and (difficult or drag))
            or (step in (Step.DROP, Step.STAND) and feet)
            or (check_only and not (traversal or step == Step.LONG))
            or (not jumping and jump != Jump())
            or (step != Step.MOVE and mode != SpeedMode.SPEED and mode.value != step.value)):
        raise ActionServiceError(400, "Check distance, mode and travel costs")
    on_ice = sheet.ice and sheet.ice.present
    ground = step in (Step.MOVE, Step.CRAWL) and mode == SpeedMode.SPEED
    if slippery is not None and (not ground or sheet.kind != TokenKind.CHARACTER):
        raise ActionServiceError(400, "Choose a ground segment for Slippery Ice")
    if ground and on_ice and slippery is None:
        raise ActionServiceError(409, "Confirm whether this segment leaves the ice")
    difficult = difficult or bool(slippery)
    crossing = ""
    if space != Space():
        if not moving:
            raise ActionServiceError(400, "Passage requires travel")
        crossing, terrain = space.crossing(sheet)
        difficult = difficult or terrain
    if step == Step.CORRECT:
        if player.player_key != "dm":
            raise ActionServiceError(403, "Only the DM can correct movement")
        return f"Movement spent corrected from {spent} to {feet} ft", feet
    if moving and participant_state(encounter, sheet.id).mountId:
        raise ActionServiceError(409, "Dismount before moving independently")
    rate = current_rate(sheet, mode)
    if not rate.feet or ConditionType.DEAD in sheet.conditions:
        raise ActionServiceError(409, "This creature cannot move with that speed")
    prone = is_prone(sheet)
    if step == Step.DROP:
        if (ConditionType.PRONE in sheet.conditions or ConditionType.PRONE in sheet.suppressedConditions
                or condition_immunity_blocks(sheet, ConditionType.PRONE)):
            raise ActionServiceError(409, "Cannot take Prone")
        return "Drop Prone · free", spent
    if step == Step.STAND:
        if not prone or sheet.cannotStand:
            raise ActionServiceError(409, "Cannot stand now")
        cost = rate.feet // 2
        label = "Stand Up"
    else:
        if prone and step != Step.CRAWL:
            raise ActionServiceError(409, "Crawl or stand first")
        surcharge = step == Step.CRAWL or (traversal and mode == SpeedMode.SPEED)
        label = f"{step.value.capitalize()} {feet} ft ({mode.value})"
        if surface:
            route = "Along vertical surface" if step == Step.VERTICAL else "Across liquid"
            label = f"{route} {feet} ft · protected only while moving · {ending}"
        charges = []
        if surcharge:
            charges.append(f"{step.value} with ordinary Speed")
        if difficult:
            charges.append("Difficult Terrain")
        if drag:
            charges.append("dragging")
        cost = feet * (1 + len(charges) + transport.charges)
        if jumping:
            label, base, approach = jump.describe(sheet, step, feet, check_only)
            # Replace only the distance price. Surcharges measure actual feet traveled.
            cost += base - feet
            cost += approach * (1 + drag + transport.charges)
            if difficult:
                label += " · Difficult Terrain during jump"
            if drag:
                label += " · dragging"
        else:
            for charge in charges:
                label += f" · +{feet} ft {charge}"
    if moving and sheet.passengerId:
        label += f" · Move with {sheet.passengerId} (no Opportunity Attacks for shared travel)"
    if transport.label:
        label += f" · {transport.label}"
    if slippery:
        label += " · Slippery Ice"
        if ice.first_entry(sheet, turn):
            label += " · DC 10 Dexterity save or Prone"
    elif ground and on_ice:
        label += " · leave Slippery Ice"
    if crossing:
        label += f" · {crossing}"
    allowance = rate.feet + sum(grant.feet for grant in sheet.dashes)
    if spent + cost > allowance:
        raise ActionServiceError(409, "Not enough movement left")
    if check_only and jumping:
        return label, spent
    if check_only:
        return f"{label} · DC 15 Strength (Athletics) check only · no movement spent", spent
    return f"{label} · spend {cost} ft · {allowance - spent - cost} ft left", spent + cost


async def travel(room: Room, player: Player, sheet: CharacterSheet, turn: str, step: Step, spent: int,
                 feet: int, mode: SpeedMode, difficult: bool, drag: bool, check_only: bool, jump: Jump, operations: ActionOperations, space: Space = Space(),
                 slippery: bool | None = None, transport: Transport = Transport(), stop: SurfaceStop = SurfaceStop()):
    label, total = plan(room, player, sheet, turn, step, spent, feet, mode, difficult, drag, check_only, jump, space, slippery, transport, stop)
    if jump.landing:
        roll = assisted_check(room, sheet, player.player_key, AbilityType.DEXTERITY, SkillType.ACROBATICS)
        roll.label = f"{label} · {roll.label}"
        roll.testDifficultyClass = 10
        roll.jumpLandingSpent = total
        roll.jumpSource = jump.source
        return await finish_test(room, sheet, roll, operations)
    if check_only:
        roll = assisted_check(room, sheet, player.player_key, AbilityType.STRENGTH, SkillType.ATHLETICS, vault=jump.vault)
        roll.label = f"{label} · {roll.label}"
        roll.testDifficultyClass = 10 if step == Step.LONG else 15
        return await finish_test(room, sheet, roll, operations)
    if step == Step.CORRECT and total == spent:
        return {"movementSpent": spent, "unchanged": True}
    def move():
        commit_travel(room, sheet.id, total, jump.source, step)

    if slippery or (slippery is False and sheet.ice and sheet.ice.present):
        result = await ice.cross(room, player, sheet, slippery, label, operations, move)
        if "outcome" in result or "roll" in result:
            result["movementSpent"] = total
        return result
    move()
    if step == Step.MOVE and mode == SpeedMode.FLY:
        record_flight(room, sheet, True)
    if step in (Step.DROP, Step.STAND):
        update_condition_state(room, sheet, ConditionType.PRONE, step == Step.DROP, operations.state_persistence)
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")
    if stop.end == SurfaceEnd.FALL:
        return await falling.resolve(room, player, sheet, turn, stop.feet, stop.entry, False, False, operations)
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"movementSpent": total, "outcome": label}


async def cast_movement_spell(room, player, sheet, spell, slot, turn, mode, confirmed, operations):
    """Resolve the opening action once, only after interruptions and payment."""
    from time import time_ns
    from dnd_board.application.action_service import _declare_spell
    from dnd_board.application.hit_spells import hit_spell_declaration
    from dnd_board.application.room_state import ActiveConcentration
    from dnd_board.character_sheet import MovementSpell, SpellDurationUnit, enum_label
    from dnd_board.rules.shared.resources import allows_slot_instead

    rule = spell.mechanics
    if not confirmed or not spell.concentration or spell.duration.unit != SpellDurationUnit.MINUTE:
        raise ActionServiceError(409, "Confirm the casting requirements")
    if slot is None and not spell.resourceId:
        raise ActionServiceError(409, "Choose a spell slot")
    if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
        raise ActionServiceError(409, "This source cannot use a spell slot")
    if mode and rule.movementOnCast != MovementAction.DASH:
        raise ActionServiceError(400, "This spell does not include a Dash")
    if rule.movementOnCast:
        current_rate(sheet, mode)
    level = slot or spell.level
    label = enum_label(spell.name)

    async def finish(interrupted):
        outcome = "Interrupted"
        if not interrupted:
            grant = MovementSpell(rule.bonusMovementActions, spell.duration.amount * 10, level, time_ns() // 1000)
            room.active_concentrations[sheet.id] = ActiveConcentration(sheet.id, spell.id, label, [], movementSpell=grant)
            outcome = rule.movementSummary
            if rule.movementOnCast and room.encounter:
                caster = operations.state_persistence.rebuild_sheet(room, sheet.id)
                state, detail = apply(participant_state(room.encounter, sheet.id), rule.movementOnCast,
                                      current_rate(caster, mode))
                room.encounter = replace_participant_state(room.encounter, state)
                outcome = f"{rule.movementOnCast.value.capitalize()} · {detail}"
        record_event(room, player, sheet.id, "spell", f"{sheet.name} · {label} L{level} · {outcome}")
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return {"roomId": room.id, "outcome": outcome}

    return await _declare_spell(room, sheet, player, spell, hit_spell_declaration(sheet, spell, "casting"),
                                slot, operations, turn, after_cast=finish)
