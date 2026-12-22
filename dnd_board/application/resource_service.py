from __future__ import annotations

from dataclasses import replace

from dnd_board.application.room_state import Room
from dnd_board.character_sheet import CharacterSheet, RestType
from dnd_board.rules.encounter import (
    EncounterState, UsageScope, interaction_usage_allowed, record_interaction_usage,
)
from dnd_board.rules.shared.resources import (
    SPELL_SLOT_RESOURCE_IDS,
    RESOURCE_DEFINITIONS,
    ResourceCost,
    ResourceDefinition,
    ResourceId,
    ResourceKey,
    ResourcePaymentScope,
    ResourceRecoveryTrigger,
    ResourceState,
    ResourceUpdate,
    recover_resources,
    spell_slot_resource_id,
    spend_resources,
)


def payable_resource_costs(
    costs: tuple[ResourceCost, ...],
    *,
    continuation: bool,
) -> tuple[ResourceCost, ...]:
    if not continuation:
        return costs
    return tuple(
        cost for cost in costs
        if cost.paymentScope == ResourcePaymentScope.PART
    )


def resolved_resource_costs(
    costs: tuple[ResourceCost, ...],
    spell_slot_level: int | None = None,
) -> tuple[ResourceCost, ...]:
    return tuple(
        ResourceCost(
            spell_slot_resource_id(spell_slot_level),
            cost.amount,
            cost.paymentScope,
        )
        if cost.resource == ResourceId.SPELL_SLOT and spell_slot_level is not None
        else cost
        for cost in costs
    )


class SpellSlotLimitError(ValueError):
    pass


def check_cast_payment(encounter: EncounterState | None, actor: str, costs: tuple[ResourceCost, ...]) -> bool:
    """Return whether this casting spends a slot. Other uses of slots do not count."""
    count = sum(cost.amount for cost in costs
                if cost.resource == ResourceId.SPELL_SLOT or cost.resource in SPELL_SLOT_RESOURCE_IDS)
    if count and (count > 1 or not interaction_usage_allowed(
        encounter, actor, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN,
    )):
        raise SpellSlotLimitError("You can spend only one spell slot to cast spells per turn")
    return count > 0


def validate_resource_payment(sheet: CharacterSheet, costs: tuple[ResourceCost, ...]) -> list[ResourceState]:
    """Compute balances without committing them while an interruption is possible."""
    states = {r.resource: ResourceState(r.resource, r.currentUses, r.maxUses) for r in sheet.resources}
    return spend_resources(list(states.values()), costs)


def spend_sheet_resources(
    room: Room,
    sheet: CharacterSheet,
    costs: tuple[ResourceCost, ...],
    spell_slot_level: int | None = None,
    *,
    casting_spell: bool = False,
) -> list[ResourceUpdate]:
    resolved_costs = resolved_resource_costs(costs, spell_slot_level)
    if not resolved_costs:
        return []
    if any(cost.resource == ResourceId.SPELL_SLOT for cost in resolved_costs):
        raise ValueError("A spell-slot cost requires a selected slot level")

    resources_by_id = {resource.resource: resource for resource in sheet.resources}
    uses_slot = casting_spell and check_cast_payment(room.encounter, sheet.id, resolved_costs)
    updated_states = validate_resource_payment(sheet, resolved_costs)
    if uses_slot and room.encounter is not None:
        room.encounter = record_interaction_usage(
            room.encounter, sheet.id, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN,
        )
    updates: list[ResourceUpdate] = []
    for state in updated_states:
        if state.current == resources_by_id[state.resource].currentUses:
            continue
        tracker = resources_by_id[state.resource]
        room.resource_uses.setdefault(sheet.tokenId, {})[tracker.id] = state.current
        updates.append(ResourceUpdate(state.resource, tracker.name, state.current, state.maximum))
    return updates


def reset_sheet_resources(
    room: Room,
    sheet: CharacterSheet,
    rest_type: RestType,
) -> list[ResourceUpdate]:
    recovery_trigger = (
        ResourceRecoveryTrigger.SHORT_REST
        if rest_type == RestType.SHORT_REST
        else ResourceRecoveryTrigger.LONG_REST
    )
    if rest_type == RestType.LONG_REST:
        extra = room.long_rest_capacity.pop(sheet.tokenId, {})
        if extra:
            # Remove temporary capacity before recovering the ordinary pool.
            resources = []
            for tracker in sheet.resources:
                maximum = max(0, tracker.maxUses - extra.get(tracker.resource, 0))
                resources.append(replace(tracker, maxUses=maximum, currentUses=min(maximum, tracker.currentUses)))
                if tracker.currentUses > maximum:
                    room.resource_uses.setdefault(sheet.tokenId, {})[tracker.id] = maximum
            sheet = replace(sheet, resources=resources)
    return recover_sheet_resources(room, sheet, recovery_trigger)


def recover_sheet_resources(
    room: Room,
    sheet: CharacterSheet,
    recovery_trigger: ResourceRecoveryTrigger,
) -> list[ResourceUpdate]:
    recovery_definitions = dict(RESOURCE_DEFINITIONS)
    for resource in sheet.resources:
        recovery_definitions[resource.resource] = ResourceDefinition(
            ResourceKey(resource.resource, resource.kind),
            resource.name,
            resource.recoveries,
        )
    recovered_states = recover_resources(
        [ResourceState(resource.resource, resource.currentUses, resource.maxUses) for resource in sheet.resources],
        recovery_definitions,
        recovery_trigger,
    )
    refreshed_resources = {
        resource.id: recovered.current
        for resource, recovered in zip(sheet.resources, recovered_states)
        if recovered.current != resource.currentUses
    }
    if not refreshed_resources:
        return []
    room.resource_uses.setdefault(sheet.tokenId, {}).update(refreshed_resources)
    return [
        ResourceUpdate(resource.resource, resource.name, refreshed_resources[resource.id], resource.maxUses)
        for resource in sheet.resources
        if resource.id in refreshed_resources
    ]
