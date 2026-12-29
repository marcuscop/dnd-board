"""Resolve all optional recovery dice before changing any participant's balance."""
from dataclasses import dataclass, replace
import random

from dnd_board.application import knockout
from dnd_board.application.character_state_service import CharacterStatePersistence, clear_death_saves
from dnd_board.application.inspiration import offer_inspiration, single_die
from dnd_board.application.resource_service import recover_sheet_resources, spend_sheet_resources
from dnd_board.character_sheet import CharacterSheet, ConditionType, ResourceTracker, RollPayload
from dnd_board.rules.shared.effects import InitiativeRefill
from dnd_board.rules.shared.resources import ResourceCost, ResourceRecovery, ResourceRecoveryTrigger


@dataclass(frozen=True)
class Choice:
    sheet: CharacterSheet
    charge: ResourceTracker
    pool: ResourceTracker
    rule: InitiativeRefill

    @property
    def key(self):
        return f"{self.sheet.id}/{self.charge.id}"

    def public(self):
        label = f"{self.charge.name} · {self.pool.name} {self.pool.currentUses} → {self.pool.maxUses}"
        if die := self.rule.healingDie:
            label += f" · Heal 1d{die.value} + {self.rule.healingBonus} HP"
        return dict(key=self.key, label=label)


def choices(sheet: CharacterSheet):
    if ConditionType.DEAD in sheet.conditions:
        return
    for charge in sheet.resources:
        rule = charge.mechanics and charge.mechanics.initiativeRefill
        if not rule or charge.currentUses < 1:
            continue
        pool = next((r for r in sheet.resources if r.resource == rule.pool), None)
        if pool and pool.currentUses < pool.maxUses:
            yield Choice(sheet, charge, pool, rule)


def select(sheets: dict[str, CharacterSheet], participants: list[str], keys: list[str]) -> list[Choice]:
    selected = [choice for key in participants if key in sheets for choice in choices(sheets[key])
                if choice.key in keys]
    if (len(selected) != len(keys) or {c.key for c in selected} != set(keys)
            or len({(c.sheet.id, c.pool.resource) for c in selected}) != len(selected)):
        raise ValueError("Check the selected recovery options and confirm who is rolling")
    return selected


async def resolve(room, selected: list[Choice], finish, delayed: bool):
    remaining = iter(selected)
    healing = {}

    async def advance(publish):
        for choice in remaining:
            if die := choice.rule.healingDie:
                roll = single_die(choice.sheet, choice.charge.name, die.value, random.randint(1, die.value),
                                  choice.rule.healingBonus)

                async def resume(kept):
                    healing[choice.key] = kept
                    return await advance(True)

                if prompt := await offer_inspiration(room, choice.sheet, roll, resume):
                    return prompt
                healing[choice.key] = roll
        return await finish(healing, publish)

    return await advance(delayed)


def _heal(room, sheet: CharacterSheet, roll: RollPayload, persistence: CharacterStatePersistence) -> str:
    detail = f"{roll.die} rolled {roll.dice[0]} + {roll.modifier}"
    if roll.dieReplacements:
        detail += f" (Heroic Inspiration replaced {roll.dieReplacements[0].original})"
    if sheet.healingBlocked or ConditionType.DEAD in sheet.conditions:
        return detail + " · healing blocked"
    gain = min(roll.total, max(0, sheet.hp.max - sheet.hp.current))
    if gain:
        room.hit_points[sheet.tokenId] = sheet.hp.current + gain
        if sheet.id in room.death_saves or sheet.id in room.knockouts:
            conditions = clear_death_saves(room, sheet.id, sheet.conditions)
            conditions = knockout.recover(room, sheet.id, conditions)
            room.condition_overrides[sheet.id] = conditions
            if ConditionType.UNCONSCIOUS not in conditions:
                stored = persistence.load_conditions(sheet.id, room.id)
                if ConditionType.UNCONSCIOUS in stored:
                    persistence.persist_conditions(room.id, sheet.id, [c for c in stored if c != ConditionType.UNCONSCIOUS])
    return detail + f" · healed {gain} HP"


def recover(room, sheet: CharacterSheet, selected: list[Choice], healing: dict[str, RollPayload],
            persistence: CharacterStatePersistence) -> list[str]:
    trigger = ResourceRecoveryTrigger.INITIATIVE
    notes = []
    resources = list(sheet.resources)
    for choice in selected:
        if choice.sheet.id != sheet.id:
            continue
        spend_sheet_resources(room, sheet, (ResourceCost(choice.charge.resource),))
        # Substitute full recovery for the automatic threshold on this roll only.
        resources[resources.index(choice.pool)] = replace(choice.pool, recoveries=(ResourceRecovery(trigger),))
        note = choice.charge.name
        if choice.key in healing:
            note += " · " + _heal(room, sheet, healing[choice.key], persistence)
        notes.append(note)
    updates = recover_sheet_resources(room, replace(sheet, resources=resources), trigger)
    return [f"{u.label} ({u.current}/{u.maximum})" for u in updates] + notes
