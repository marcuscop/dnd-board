"""Session-only proposals. Only server-registered, already parsed actions can be resumed."""
from dataclasses import dataclass, field
from enum import StrEnum
import json
from typing import Any, Awaitable, Callable, Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from dnd_board.application import arcane_hand
from dnd_board.application.influence import Decision as InfluenceDecision
from dnd_board.application.action_service import ActionServiceError, bound_weapon_selection, check_bonus_strike, find_attack, find_spell
from dnd_board.application.campaign_state import ActionPolicy
from dnd_board.character_sheet import Cover, CharacterSheet, RollPayload, SpellId, SpellAreaShape, SpellRangeType, attack_needs_distance, enum_key, enum_label, sanitize_identifier
from dnd_board.rules.shared.character_effects import first_attack_roll_effect


class Kind(StrEnum):
    ATTACK = "Attack"
    IMPROVISED = "Improvised weapon"
    DAMAGE = "Damage"
    VOLLEY = "Cast darts"
    SPELL = "Cast"
    SPELL_ATTACK = "Spell attack"
    CHECK = "Ability check"
    SAVE = "Saving throw"
    FEATURE = "Feature"
    TABLE = "Table spell"
    AREA = "Sustained area"
    REPEAT = "Sustained melee spell"
    CONJURED = "Conjured weapon"
    PROTECTION = "Protection"
    MARK = "Mark"
    READY = "Ready"
    MOVEMENT = "Movement"
    TRANSPORT = "Transport"
    RIDE = "Riding"
    FIRST_AID = "First aid"
    HELP = "Help"
    HOLY_WATER = "Holy Water"
    LIGHTING = "Lighting"
    SAMPLE = "Sample task"
    ALCHEMY = "Alchemist’s Supplies"
    TINDERBOX = "Tinderbox"
    INVENTORY = "Use equipment"
    POUR = "Pour Oil"
    OIL = "Oil"
    ACID = "Acid"
    FLASK = "Alchemist's Fire"
    EXTINGUISH = "Extinguish self"
    INFLUENCE = "Influence"
    HIDE = "Hide or Search"
    DODGE = "Dodge"
    BOND = "Weapon bond"
    EXCHANGE = "Exchange"
    UNARMED = "Unarmed strike"


class TargetMode(StrEnum):
    NONE = "none"
    SELF = "self"
    SINGLE = "single"
    AREA = "area"
    GROUP = "group"


TargetSight = Literal["seen", "unseen", "absent"]


class Ruling(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cover: dict[str, Cover] = Field(default_factory=dict)
    influence: InfluenceDecision | None = None
    improvised: str | None = None
    targets: list[str] | None = None
    distanceFeet: StrictInt | None = None
    withinFiveFeet: StrictBool | None = None
    defenderSeesAttacker: StrictBool | None = None
    targetSight: TargetSight | None = None
    nearbyEnemy: str | None = None


@dataclass
class Proposal:
    actor: str
    owner: str
    turn: str | None
    handler: Callable[..., Awaitable]
    arguments: dict[str, Any]
    label: str
    mode: TargetMode
    targets: list[str]
    intent: str
    attack: bool
    eligible: list[str]
    ranges: tuple[int, int] | None = None
    underwater: bool = False
    reachFeet: int | None = None
    maximum: int | None = None
    influence: dict | None = None
    improvised: dict | None = None
    id: str = field(default_factory=lambda: uuid4().hex)

    def public(self):
        return dict(id=self.id, actor=self.actor, label=self.label, mode=self.mode,
                    targets=self.targets, eligible=self.eligible, intent=self.intent, attack=self.attack,
                    **(dict(improvised=self.improvised, underwater=self.underwater) if self.improvised else {}),
                    **(dict(influence=self.influence) if self.influence else {}),
                    **(dict(reviewSight=True) if self.arguments.get("reviewSight") else {}),
                    **(dict(maximum=self.maximum) if self.maximum else {}),
                    **(dict(reachFeet=self.reachFeet, distanceFeet=self.arguments.get("distanceFeet")) if self.reachFeet else {}),
                    **(dict(ranges=self.ranges, underwater=self.underwater, distanceFeet=self.arguments["distanceFeet"]) if self.ranges else {}))


@dataclass
class Selection:
    actor: str
    remaining: list[str]
    close: bool
    sees: bool | None
    targetSight: TargetSight | None = None
    roll_id: str | None = None
    distanceFeet: int | None = None
    cover: dict[str, Cover] = field(default_factory=dict)
    nearbyEnemy: bool = False
    # A readied volley binds one independent roll to each preselected recipient.
    defenseChecked: set[str] = field(default_factory=set)
    projectiles: list[tuple[str, RollPayload]] = field(default_factory=list)


def turn(room):
    return room.encounter.turnId if room.encounter else None


def describe(kind: Kind, sheet: CharacterSheet, args: dict):
    mode, attack = TargetMode.NONE, False
    label = kind.value
    option_label = args.get("weaponOption")
    detail = ""
    try:
        if kind in (Kind.ATTACK, Kind.DAMAGE):
            weapon = find_attack(sheet, args["attackId"], damage_only=kind == Kind.DAMAGE)
            if args.get("bonus"):
                check_bonus_strike(sheet, weapon)
            detail, mode, attack = weapon.name, TargetMode.SINGLE, kind == Kind.ATTACK
            for option in weapon.weaponAttackOptions or ():
                if enum_key(option.id) == option_label and option.modification.damageDice:
                    option_label = option.label
                    break
        elif kind == Kind.FEATURE and "ability_id" in args and (entry := next(
            (e for e in sheet.abilities if sanitize_identifier(e.id) == sanitize_identifier(args["ability_id"])), None
        )) and (selection := bound_weapon_selection(sheet, entry, args["action_id"])):
            _, weapon = selection
            mode, attack = TargetMode.SINGLE, True
            detail = f"{entry.name} · {weapon.name} · {enum_label(entry.activation)}"
            if option_label and option_label.startswith("bond-"):
                from dnd_board.application.weapon_bonds import attack_choices
                option_label = next((c.label for c in attack_choices(sheet, weapon) if c.key == option_label), None)
            elif option_label is not None:
                option_label = next((o.label for o in weapon.weaponAttackOptions or () if enum_key(o.id) == option_label), None)
            if args.get("weaponOption") is not None and not option_label:
                raise HTTPException(409, "Choose a current weapon option")
        elif kind == Kind.REPEAT:
            if not args["confirmed"]:
                raise HTTPException(409, "Confirm placement or reach")
            command = args.get("hand")
            if args["action"] in ("athletics", "acrobatics"):
                hold = next((h for h in sheet.handHolds if (h.startedAt, h.revision) ==
                             (args["startedAt"], args["revision"])), None)
                if not hold or command:
                    raise HTTPException(409, "Check the current hold")
                detail = f"Escape {hold.name}’s Arcane Hand · {args['action']} · DC {hold.dc}"
            elif args["action"] in ("place", "open"):
                spell = find_spell(sheet, args.get("castKey") or "")
                rule = spell.mechanics and spell.mechanics.repeatedAttack
                attack = args["action"] == "open"
                if not rule or not (rule.opening if attack else rule.optionalOpening):
                    raise HTTPException(409, "Choose a valid opening for this spell")
                placement = rule.opening or "Place the force within 60 feet."
                detail = f"{enum_label(spell.name)} · {enum_label(spell.castingTime)} · {placement}"
                if bool(command) != (spell.id == SpellId.BIGBY_S_HAND) or command == arcane_hand.Mode.CRUSH:
                    raise HTTPException(409, "Choose a valid hand effect")
                if not command:
                    detail += " Target within 5 feet." if attack else " · no attack"
                if attack:
                    mode = TargetMode.SINGLE
                if args["castKey"].strip().lower().startswith("pact-"):
                    detail += " · Pact Magic"
            else:
                active = sheet.activeConcentration
                state = active.repeatedAttack if active else None
                if not state or (args["startedAt"], args["revision"]) != (state.startedAt, state.revision):
                    raise HTTPException(409, "Check the active spell")
                if args["action"] == "move" and (not state.moveFeet or state.relocation):
                    raise HTTPException(409, "This spell cannot move")
                detail = f"{active.spellName} · level {state.level}"
                if bool(command) != bool(state.hand):
                    raise HTTPException(409, "Check the current hand effect")
                if command:
                    detail += " · Bonus Action"
                    if command != arcane_hand.Mode.CRUSH:
                        detail += " · " + state.relocation
                elif state.relocation:
                    detail += f" · Bonus Action · {state.relocation} Target within 5 feet."
                elif state.moveFeet:
                    detail += " · Bonus Action · move up to 20 feet"
                    detail += " · target within 5 feet of the force" if args["action"] == "strike" else " · no attack"
                else:
                    detail += " · Magic action · target within reach"
                if args["action"] == "strike":
                    mode, attack = TargetMode.SINGLE, True
            if command:
                detail += " · " + arcane_hand.LABEL[command]
                mode = TargetMode.NONE if command == arcane_hand.Mode.INTERPOSE else TargetMode.SINGLE
                attack = command == arcane_hand.Mode.FIST
        elif kind == Kind.CONJURED:
            if args["action"] == "cast":
                spell = find_spell(sheet, args.get("castKey") or "", conjured=True)
                detail = f"Cast {enum_label(spell.name)} · Bonus Action · free hand"
            else:
                active = sheet.activeConcentration
                if not active or not active.conjuredWeapon:
                    raise HTTPException(409, "No conjured weapon")
                detail = f"{args['action']} · {active.spellName}"
                if args["action"] == "strike":
                    detail += " · Magic action · melee spell attack within reach"
                    mode, attack = TargetMode.SINGLE, True
        elif "spell_id" in args:
            spell = find_spell(sheet, args["spell_id"])
            detail = f"{enum_label(spell.name)} · {spell.targeting.summary}"
            if spell.mechanics and spell.mechanics.bonusMovementActions:
                detail += " · " + spell.mechanics.movementSummary
                if args.get("dashMode"):
                    detail += " · " + args["dashMode"].value
            if spell.targeting.attackNote:
                detail += f" · {spell.targeting.attackNote}"
            attack = kind == Kind.SPELL_ATTACK or any(
                first_attack_roll_effect(root) for root in (spell.mechanics.activatedEffects if spell.mechanics else [])
            )
            if spell.targeting.reactionGroup or spell.targeting.willingTouchesPerLevel:
                mode = TargetMode.GROUP
            elif spell.targeting.area.shape != SpellAreaShape.NONE and not attack:
                mode = TargetMode.AREA
            elif spell.targeting.rangeType == SpellRangeType.SELF and not attack:
                mode = TargetMode.SELF
            else:
                mode = TargetMode.SINGLE
            if args["spell_id"].lower().startswith("pact-"):
                detail += " · Pact Magic"
            if spell.quickeningCost:
                detail += " · Quickened"
        else:
            request = args.get("request")
            parts = [args.get(k) for k in ("ability", "skill", "tool", "action", "castKey", "key",
                                            "resource_id", "ability_id", "action_id", "targetSheetId", "mode", "equipmentInstanceId")]
            if request:
                if kind == Kind.READY and hasattr(request, "response"):
                    parts.append(request.response.value)
                parts.extend(getattr(request, k, None) for k in ("castKey", "trigger", "action", "target"))
            if kind == Kind.PROTECTION:
                parts.extend(args["targets"])
            detail = " · ".join(str(x) if not isinstance(x, list) else ", ".join(map(str, x)) for x in parts if x)
    except ActionServiceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
    pieces = [label, detail, option_label]
    if args.get("bonus"):
        pieces.append("Bonus Action")
    for key, title in (("effectIndex", "Effect"), ("instanceIndex", "Part"), ("choiceIndex", "Option")):
        if args.get(key) is not None and (key != "effectIndex" or args[key]):
            pieces.append(f"{title} {args[key] + 1}")
    if args.get("spellSlotLevel") is not None:
        pieces.append(f"Slot {args['spellSlotLevel']}")
    if args.get("difficultyClass") is not None:
        pieces.append(f"DC {args['difficultyClass']}")
    return " · ".join(filter(None, pieces)), mode, attack


def parse_targets(raw):
    if raw is None:
        return []
    try:
        values = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Invalid target list")
    if not isinstance(values, list) or not all(isinstance(x, str) for x in values):
        raise HTTPException(400, "Expected a list of target IDs")
    return values


def validate_targets(mode, ids, actor, visible):
    if len(ids) != len(set(ids)) or any(i not in visible for i in ids):
        raise HTTPException(400, "Choose distinct visible targets")
    if ids and (mode == TargetMode.NONE or (mode == TargetMode.SELF and ids != [actor])
                or (mode not in (TargetMode.AREA, TargetMode.GROUP) and len(ids) > 1)):
        raise HTTPException(400, "Invalid number or type of targets")


def spell_group(spell, args, actor, visible, ids, current):
    if scaling := spell.targeting.willingTouchesPerLevel:
        if args.get("triggerId") is not None or not args.get("confirmed"):
            raise HTTPException(400, "Confirm components, willingness, touch and clear paths")
        if args.get("turnId") != current:
            raise HTTPException(409, "The turn changed")
        maximum = 1 + scaling * ((args.get("spellSlotLevel") or spell.level) - spell.level)
        if not 1 <= len(ids) <= maximum:
            raise HTTPException(400, f"Choose 1 to {maximum} willing recipients")
        return f"Touch · up to {maximum} willing creatures · components and clear paths", maximum
    return reaction_group(spell, args, actor, visible, ids, current)


def reaction_group(spell, args, actor, visible, ids, current):
    rule = spell.targeting.reactionGroup
    trigger = visible.get(args.get("triggerId"))
    if not trigger or not args.get("confirmed"):
        raise HTTPException(400, "Choose the trigger and confirm components, sight, range and clear paths")
    if args.get("turnId") != current:
        raise HTTPException(409, "The turn changed")
    if not 1 <= len(ids) <= rule.maximum:
        raise HTTPException(400, f"Choose 1 to {rule.maximum} {rule.recipients}")
    origin = "self" if trigger.id == actor.id else f"{trigger.name} in sight"
    return f"Reaction · {rule.trigger} {origin} · up to {rule.maximum} {rule.recipients} · clear paths", rule.maximum


def needs_ruling(attack, target, ruling):
    if not attack or not target:
        return False
    close = attack_needs_distance(target)
    return ((close and ruling.withinFiveFeet is None)
            or (target.dodging and ruling.defenderSeesAttacker is None))


def needs_review(policy, kind, mode):
    return policy == ActionPolicy.APPROVAL or (
        policy == ActionPolicy.ADJUDICATION and (
            mode in (TargetMode.SINGLE, TargetMode.AREA, TargetMode.GROUP)
            or kind in (Kind.HIDE, Kind.INVENTORY, Kind.SAMPLE, Kind.ALCHEMY, Kind.TINDERBOX, Kind.POUR, Kind.OIL, Kind.HOLY_WATER, Kind.ACID, Kind.FLASK, Kind.REPEAT, Kind.VOLLEY, Kind.PROTECTION, Kind.MARK, Kind.AREA, Kind.FIRST_AID, Kind.RIDE, Kind.TRANSPORT, Kind.HELP, Kind.UNARMED)
        )
    )


def check_cast(kind, actor, args):
    """Check current speech before queuing or approving a new casting."""
    from dnd_board.application.action_service import PACT_PREFIX
    from dnd_board.character_sheet import spell_cast_key
    from dnd_board.rules.metamagic import QUICKENED_KEY_PREFIX
    from dnd_board.rules.shared.condition_effects import casting_restriction, speechless_condition

    if kind not in (Kind.TABLE, Kind.SPELL, Kind.SPELL_ATTACK, Kind.READY, Kind.VOLLEY,
                    Kind.PROTECTION, Kind.AREA, Kind.CONJURED, Kind.MARK, Kind.REPEAT):
        return
    if not actor.voiceBlocked and not speechless_condition(actor):
        return
    if kind == Kind.TABLE:
        from dnd_board.application.table_spells import casting_options
        key = args["key"]
        if key == "continue" and actor.activeConcentration:
            key = "ritual-" + enum_key(actor.activeConcentration.spellId)
        spell = next((o.spell for o in casting_options(actor) if o.key == key), None)
    else:
        if kind in (Kind.SPELL, Kind.SPELL_ATTACK):
            raw = args["spell_id"]
        elif kind in (Kind.READY, Kind.VOLLEY):
            raw = getattr(args["request"], "castKey", None)
        elif kind == Kind.PROTECTION or (kind in (Kind.AREA, Kind.CONJURED, Kind.MARK, Kind.REPEAT)
                                         and args["action"] in ("cast", "open", "place")):
            raw = args.get("castKey")
        else:
            return
        if not raw:
            return
        method = raw.strip().lower()
        key = method.removeprefix(PACT_PREFIX).removeprefix(QUICKENED_KEY_PREFIX)
        spell = next((s for s in actor.spells if spell_cast_key(actor, s).lower() == key), None)
        if spell and kind == Kind.SPELL and not speechless_condition(actor) and any(
            part.castKey.lower() == key and part.effectIndex == args.get("effectIndex", 0)
            and part.choiceIndex == (args.get("choiceIndex") or 0)
            and part.pactSlot == method.startswith(PACT_PREFIX)
            and part.slotLevel == (args.get("spellSlotLevel") or (spell.level if not spell.resourceId else 0))
            and (args.get("instanceIndex") or 0) in part.remaining for part in actor.spellParts
        ):
            return
    if spell and (reason := casting_restriction(actor, spell)):
        raise HTTPException(400 if speechless_condition(actor) else 409, reason)
