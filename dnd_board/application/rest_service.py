from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from dnd_board.application.room_state import PendingRest, RestGrantPrompt, RestGrantTarget, Room
from dnd_board.character_sheet import CharacterSheet, ConditionType, RestType, TokenKind, enum_key, enum_label, enum_value
from dnd_board.rules.feats import GENERAL_FEATS, selected_general_feat_types
from dnd_board.rules.rest import HitDieSpend, can_benefit_from_rest
from dnd_board.rules.shared.resources import (
    RESOURCE_DEFINITIONS, ResourceId, ResourceRecoveryTrigger, RestGrantCount, RestGrantRecipient,
    rest_grant_requirements_met,
)
from dnd_board.rules.species import SpeciesType, species_definition


def _trigger(rest_type: RestType) -> ResourceRecoveryTrigger:
    if rest_type == RestType.SHORT_REST:
        return ResourceRecoveryTrigger.SHORT_REST
    return ResourceRecoveryTrigger.LONG_REST


def rest_name(sheet, party):
    if any(other.id != sheet.id and other.name == sheet.name for other in party):
        return f"{sheet.name} ({sheet.id})"
    return sheet.name


def prepare_rest(
    sheets: list[CharacterSheet],
    rest_type: RestType,
    initiator_player_key: str,
    hit_dice_by_sheet: dict[str, list[HitDieSpend]],
    *, participants: tuple[str, ...] | None = None,
) -> PendingRest:
    trigger = _trigger(rest_type)
    prompts: dict[str, RestGrantPrompt] = {}
    for source in sheets:
        if participants is not None and source.id not in participants:
            continue
        if source.kind != TokenKind.CHARACTER or not can_benefit_from_rest(source):
            continue
        for feat in sorted(selected_general_feat_types(source.features), key=enum_key):
            for grant in GENERAL_FEATS[feat].restGrants:
                if trigger not in grant.triggers or not rest_grant_requirements_met(grant, source.proficiencies):
                    continue
                if grant.recipient != RestGrantRecipient.ALLY:
                    raise ValueError("Unsupported rest grant recipient")
                if grant.maximumTargets != RestGrantCount.PROFICIENCY_BONUS:
                    raise ValueError("Unsupported rest grant target count")
                targets = tuple(
                    RestGrantTarget(sheet.id, rest_name(sheet, sheets))
                    for sheet in sheets
                    if sheet.id != source.id
                    and sheet.kind == TokenKind.CHARACTER
                    and ConditionType.DEAD not in sheet.conditions
                    and (not grant.requiresHearing or ConditionType.DEAFENED not in sheet.conditions)
                    and resource_available(sheet, grant.resource)
                )
                if not targets:
                    continue
                prompt = RestGrantPrompt(
                    id=uuid4().hex,
                    sourceSheetId=source.id,
                    sourceName=rest_name(source, sheets),
                    ownerPlayerKey=source.owner,
                    label=f"{enum_label(feat)}: {grant.resource.value}",
                    resource=grant.resource,
                    maximumTargets=min(source.proficiencyBonus, len(targets)),
                    targets=targets,
                    instructions=grant.instructions,
                )
                prompts[prompt.id] = prompt
    return PendingRest(
        id=uuid4().hex,
        restType=rest_type,
        initiatorPlayerKey=initiator_player_key,
        hitDiceBySheet=hit_dice_by_sheet,
        prompts=prompts,
        participants=participants,
        choices={prompt_id: None for prompt_id in prompts},
    )


def resource_available(sheet: CharacterSheet, resource_id: ResourceId) -> bool:
    resource = next((item for item in sheet.resources if item.resource == resource_id), None)
    return resource is not None and (
        resource.currentUses < resource.maxUses or RESOURCE_DEFINITIONS[resource_id].transferableOverflow
    )


def visible_rest_prompts(rest: PendingRest | None, player_key: str, is_dm: bool) -> list[RestGrantPrompt]:
    if rest is None:
        return []
    return [
        prompt for prompt in rest.prompts.values()
        if rest.choices[prompt.id] is None
        and (is_dm or prompt.ownerPlayerKey == player_key)
    ]


def choose_rest_grant(rest: PendingRest, prompt_id: str, target_ids: list[str]) -> None:
    prompt = rest.prompts.get(prompt_id)
    if prompt is None or rest.choices.get(prompt_id) is not None or rest.committing:
        raise ValueError("Rest prompt is no longer available")
    eligible = {target.sheetId for target in prompt.targets}
    selected = tuple(target_ids)
    if len(selected) != len(set(selected)) or len(selected) > prompt.maximumTargets or any(target not in eligible for target in selected):
        raise ValueError("Choose distinct eligible allies within the target limit")
    reserved = {
        target
        for other_id, choice in rest.choices.items()
        if other_id != prompt_id and rest.prompts[other_id].resource == prompt.resource
        for target in choice or ()
    }
    if not RESOURCE_DEFINITIONS[prompt.resource].transferableOverflow and any(target in reserved for target in selected):
        raise ValueError("An ally has already been chosen for this resource")
    rest.choices[prompt_id] = selected


def rest_ready_to_commit(rest: PendingRest) -> bool:
    return all(choice is not None for choice in rest.choices.values())


def meditation_minutes(sheet: CharacterSheet) -> int | None:
    species = enum_value(SpeciesType, sheet.race)
    if species and sheet.kind == TokenKind.CHARACTER:
        return next((t.meditationMinutes for t in species_definition(species).traits if t.meditationMinutes), None)
    return None


def _self_grants(source: CharacterSheet, rest_type: RestType):
    species = enum_value(SpeciesType, source.race)
    if species is None or source.kind != TokenKind.CHARACTER or not can_benefit_from_rest(source):
        return
    for trait in species_definition(species).traits:
        for grant in trait.restGrants:
            if _trigger(rest_type) not in grant.triggers or not rest_grant_requirements_met(grant, source.proficiencies):
                continue
            if grant.recipient != RestGrantRecipient.SELF or grant.maximumTargets != RestGrantCount.ONE:
                raise ValueError("Unsupported species rest grant")
            yield RestGrantPrompt(
                id=uuid4().hex, sourceSheetId=source.id, sourceName=source.name, ownerPlayerKey=source.owner,
                label=f"{enum_label(trait.traitType)}: {grant.resource.value}",
                resource=grant.resource, maximumTargets=1, targets=(RestGrantTarget(source.id, source.name),),
            )


def apply_rest_grants(
    room: Room, rest: PendingRest, sheets: list[CharacterSheet],
) -> list[tuple[RestGrantPrompt, str | None]]:
    by_id = {sheet.id: sheet for sheet in sheets}
    awards = [(prompt, sheet) for sheet in sheets
              if rest.participants is None or sheet.id in rest.participants
              for prompt in _self_grants(sheet, rest.restType)]
    awards.extend(
        (rest.prompts[prompt_id], by_id[target_id])
        for prompt_id, chosen in rest.choices.items()
        for target_id in chosen or () if target_id in by_id
    )
    summaries: list[tuple[RestGrantPrompt, str | None]] = []
    for prompt, target in awards:
        resource = next((item for item in target.resources if item.resource == prompt.resource), None)
        if resource is None:
            continue
        # A Hit Die reroll or an earlier award can change the projected balance during this rest.
        uses = room.resource_uses.setdefault(target.tokenId, {})
        current = uses.get(resource.id, resource.currentUses)
        if current >= resource.maxUses:
            if RESOURCE_DEFINITIONS[prompt.resource].transferableOverflow:
                recipient = replace(prompt, sourceSheetId=target.id, sourceName=target.name, ownerPlayerKey=target.owner)
                summaries.append((recipient, None))
            continue
        uses[resource.id] = current + 1
        summary = (
            f"{rest_name(target, sheets)} gains {prompt.resource.value}"
            if prompt.sourceSheetId == target.id
            else f"{prompt.sourceName} grants {prompt.resource.value} to {rest_name(target, sheets)}"
        )
        summaries.append((prompt, summary))
    return summaries
