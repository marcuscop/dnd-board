import { Improvised } from "./Improvised";
import { Influence } from "./Influence";
import { Hiding } from "./Hiding";
import { useSightReview } from "./AttackSight";
import { StepWind } from "./StepWind";
import { RemainingAttacks } from "./Charges";
import { flurryKey, flurryLabel, strikeParams, StrikeCost, strikes, UnarmedActions } from "./UnarmedActions";
import { LoadControl } from "./LoadControl";
import { HearingCheck, SightCheck, useSight } from "./Weather";
import { useCheckEquipment } from "./CheckEquipment";
import { Utilize } from "./Utilize";
import { Tinderbox, hasTinderbox } from "./Tinderbox";
import { Lighting, devices } from "./Lighting";
import { PourOil } from "./GroundOil";
import { Flask, flasks, thrownGear, type Gear } from "./Flask";
import { Burning } from "./Burning";
import { MeleeReach, WeaponRange, rangeError } from "./WeaponRange";
import { RidingControl, DirectMount } from "./RidingControl";
import { descentLabel, FallControl } from "./FallControl";
import { steps, TravelControl, type Step } from "./TravelControl";
import { HandChoice, type HandMode } from "./ArcaneHand";
import { RepeatedAttack } from "./RepeatedAttack";
import { createPortal } from "react-dom";
import { compact, Targets } from "./Targets";
import { ConjuredWeapon, missingPreparation } from "./ConjuredWeapon";
import { RecoverAmmunition } from "./Ammunition";
import { ItemActivation, activation } from "./ItemActivation";
import { FirstAid } from "./FirstAid";
import { HelpControl } from "./HelpControl";
import { DartVolley, ManualDartHint } from "./DartVolley";
import { useEffect, useLayoutEffect, useId, useMemo, useRef, useState } from "react";
import { ReadyControl, canTakeAction } from "./ReadyControl";
import { DefenseHint } from "./DefenseControl";
import { HoldSpell, ReleaseSpell } from "./HeldSpell";
import { postJson } from "../api/client";
import { TokenKind, type ActionPolicy, type CharacterSheet, type EncounterState, type SpellControlProjection } from "../types";
import { cleanName, formatSigned, shortAbilityName } from "./sheetUtils";
import "./QuickBar.css";

type Props = {
  inline?: boolean;
  dock?: HTMLElement | null;
  roomId: string;
  playerKey: string;
  sheet: CharacterSheet;
  sheets: CharacterSheet[];
  turnId?: string;
  loadingTurn: boolean;
  encounter?: EncounterState | null;
  disabled: boolean;
  reload: () => Promise<void>;
  policy: ActionPolicy;
  onOpenSheet?: () => void;
};

type Spell = CharacterSheet["spells"][number];
type Payment = SpellControlProjection["castOptions"][number];
type Query = Record<string, string | number | undefined>;
type Action = {
  id: string;
  utilize?: CharacterSheet["checkTools"][number];
  gear?: Gear;
  item?: CharacterSheet["equipment"][number];
  name: string;
  detail: string;
  terms?: string;
  reason?: string;
  spell?: Spell;
  ready?: Spell;
  step?: Step;
  strike?: keyof typeof strikes;
  flurryStrike?: string;
  readyAttack?: "declare" | "respond";
  release?: boolean;
  attack?: CharacterSheet["attacks"][number];
  path?: string;
  params?: Query;
  check?: boolean;
  description?: string;
};

const encode = encodeURIComponent;
const slotKey = (p: Pick<Payment, "slotLevel" | "pactSlot">) => (p.pactSlot ? "pact-" : "") + p.slotLevel;

function actions(sheet: CharacterSheet, dm: boolean, turnId?: string, encounter?: EncounterState | null): Action[] {
  const slowFall = sheet.features.some(f => f.mechanics?.fallReactionReduction);
  const list: Action[] = [{ id: "fall", name: sheet.delayedImpact ? "Resolve fall · Delayed impact" : descentLabel(sheet) ? "Resolve fall · Protected descent" : slowFall ? "Resolve fall · Slow Fall" : "Resolve fall",
    terms: "falling flight flying landing water hover" + (slowFall ? " slow fall" : "") + (descentLabel(sheet) ? " feather fall " + descentLabel(sheet) : ""),
    detail: descentLabel(sheet) || (sheet.flightLoss ? sheet.flightLoss + " · check hover if flying" : "Distance and landing damage") }];
  if (dm && !encounter && sheet.ammunitionFight) list.push({
    id: "recover-ammunition", name: "Recover ammunition", terms: "arrows bolts", detail: "1 minute after combat"
  });
  const f = sheet.flurry;
  const sequence = f && { flurryStrike: flurryKey(sheet), detail: flurryLabel(f),
    reason: f.strike === 1 && !f.focus ? "No Focus Points left" : undefined };
  if (f && f.strike > 1) list.push({id: "flurry/end", name: "End Flurry of Blows",
    detail: "Forfeit remaining strikes without a refund", path: "flurry/end", params: {flurryStrike: flurryKey(sheet)}});
  if (sheet.kind === TokenKind.CHARACTER || sheet.tradeOpen != null) {
    for (const strike of Object.keys(strikes) as (keyof typeof strikes)[]) {
      if (sequence) list.push({id: "flurry/" + strike, strike, name: "Flurry · " + strikes[strike],
        terms: "flurry of blows " + strikes[strike], ...sequence});
      list.push({id: "strike/" + strike, strike, name: strikes[strike],
        terms: (sheet.bonusStrike ? "bonus unarmed strike bonus " + strikes[strike] + " " : "unarmed strike ") + (strike === "push" ? "shove away" : ""),
        detail: (sheet.bonusStrike ? "Attack or Bonus Action · Martial Arts" : "Attack") + " · 5 ft · Strength or Dexterity save"});
    }
  }
  if (sheet.kind === TokenKind.CHARACTER) {
    if (sheet.loadOptions) list.push({id: "load", name: "Carrying capacity",
      terms: "load weight carry drag lift push release strength", detail: sheet.load?.mode
        ? sheet.load.mode + " · " + sheet.load.pounds + " lb" : "Track a heavy load"});
    for (const item of sheet.equipment) {
      const use = activation(sheet, item);
      if (use && item.charges) list.push({
        id: "inventory/" + item.id, item, name: item.name,
        detail: (use === "knock" ? "Cast Knock · Magic" : "Stabilize · Utilize") + " · " + item.charges + " uses",
        terms: (use === "knock" ? "open unlock" : "first aid dying") + (sheet.fastHands ? " fast hands" : "")
      });
    }
    if (hasTinderbox(sheet, encounter)) list.push({id:"tinderbox", name:"Tinderbox", detail:"Light ground Oil or start a fire",
      terms:"kindle fire oil ignition ignite exposed fuel light campfire"});
    if (devices(sheet).length) list.push({id:"lighting", name:"Lighting", detail:"Manage portable lights",
      terms:"oil fuel fill lamp lantern hooded bullseye raise lower tinderbox light ignite extinguish fast hands snuff " + devices(sheet).map(i => i.name).join(" ")});
    if (flasks(sheet, "oil").length) list.push({id:"pour-oil", name:"Pour Oil", detail:"Utilize · Level 5-foot square", terms:"ground oil pour spill flask fast hands"});
    for (const gear of Object.keys(thrownGear) as Gear[]) {
      if (flasks(sheet, gear).length) {
        const spec = thrownGear[gear];
        list.push({id: gear, gear, name: "Throw " + spec.name, detail: "Replace one attack · 20 ft", terms: spec.terms});
      }
    }
  }
  list.push({id:"improvised", name:"Improvised weapon", terms:"throw object misused weapon attack rock bottle table leg",
    detail:"One attack · DM chooses damage or equivalent"});
  list.push({id:"influence", name:"Influence", terms:"persuade intimidate deceive amuse coax animal handling npc",
    detail:"Action · Request a DM ruling"});
  list.push({id:"hide", name:sheet.hidden ? "End Hide" : "Hide", terms:"stealth invisible hiding noise discovery",
    detail:sheet.hidden ? "Discovery DC " + sheet.hidden.dc : "DC 15 Dexterity (Stealth)" + (sheet.bonusHide ? " · " + sheet.bonusHide : "")});
  list.push({id:"find-hidden", name:"Search for a hidden enemy", terms:"perception find hidden", detail:"Action · Wisdom (Perception)"});
  if (sheet.burning && (!encounter || canTakeAction(encounter, sheet.id))) {
    list.push({ id: "extinguish", name: "Extinguish self", detail: "Action · Roll on the ground and stay Prone",
      terms: "burning fire stop drop roll put out flames" });
  }
  if (turnId) {
    const participant = encounter?.participantStates.find(p => p.participantId === sheet.id);
    if (participant && sheet.kind === TokenKind.CHARACTER && (participant.mountId || encounter?.currentParticipantId === sheet.id)) {
      list.push({ id: "ride", name: participant.mountId ? "Dismount or stay mounted" : "Mount a creature",
        detail: participant?.controlling ? "Controlled mount" : "Riding", terms: "riding ride unseat fall prone saddle" });
    }
    if (encounter?.currentParticipantId === sheet.id) {
      if (sheet.compulsoryDash) {
        const choices = sheet.bonusMovementActions.includes("dash") ? ["action", "bonus"] : ["action"];
        for (const cost of choices) {
          const bonus = cost === "bonus";
          const available = bonus ? participant?.resources.some(r => r.resource === "bonusAction" && r.current > 0)
            : canTakeAction(encounter, sheet.id);
          list.push({id: "flee/" + cost, name: "Dash to flee · " + (bonus ? "Bonus Action" : "Action"),
            path: "movement", params: {action:"dash", bonus:String(bonus)}, terms:"fear frightened escape",
            detail:"Then move away by the safest route", reason: available ? undefined : "Action unavailable"});
        }
      }
      for (const action of sheet.activeConcentration?.movementSpell?.actions ?? []) {
        if (sheet.compulsoryDash && action === "dash") continue;
        const name = action === "dash" ? "Dash" : "Disengage";
        list.push({id: "spell-move/" + action, name: name + " · Bonus Action",
          path: "movement", params: {action, bonus: "true"}, terms: sheet.activeConcentration?.spellName ?? "",
          detail: "Bonus Action · No spell slot",
          reason: participant?.resources.some(r => r.resource === "bonusAction" && r.current > 0)
            ? undefined : "Bonus Action unavailable"});
      }
      if (sheet.stepWind) list.push({id: "step-wind", name: "Step of the Wind",
        terms: "bonus dash disengage jump focus" + (sheet.stepWind.passenger ? " passenger" : ""),
        detail: "Bonus Action · Dash or spend 1 Focus for Disengage and double jumps"});
      if (sheet.patientDefense) {
        const defense = sheet.patientDefense;
        const available = encounter.status === "active" && participant?.resources.some(r => r.resource === "bonusAction" && r.current > 0);
        for (const option of ["free", "focused"] as const) {
          const focused = option === "focused";
          list.push({ id: "patient-defense/" + option, path: "patient-defense", params: { focused: String(focused) },
            name: defense[option], detail: defense.focus + " Focus left" + (focused && !sheet.speed ? " · No Dodge benefit at zero Speed" : ""),
            terms: focused ? "dodge disengage heightened focus" : "disengage",
            reason: !available ? "Bonus Action unavailable" : focused && !defense.focus ? "No Focus Points left" : undefined });
        }
      }
      if (participant?.controlling) list.push({ id: "direct-mount", name: "Direct mount", detail: "Shared turn",
        terms: "riding command dash disengage dodge move travel" });
      for (const { step, name } of steps(sheet, !!participant?.mountId)) list.push({
        id: "travel/" + step, step, name,
        terms: "movement " + (sheet.kind === TokenKind.CHARACTER && (step === "move" || step === "crawl") ? "slippery ice " : "") +
          (step === "stand" || step === "drop" ? "" : "difficult terrain dragging carry grappled fast wrestler occupied space passage ") +
          (step === "long" || step === "high" ? sheet.fixedJumps.map(g => g.sourceLabel).join(" ") + " " : "") +
          (step === "vertical" ? "acrobatic movement vertical surface wall run" : step === "liquid" ? "acrobatic movement across water liquid run" : step === "long" ? "jumping athletics acrobatics vault" : step === "high" ? "jumping reach" : step === "stand" ? "prone rise" : step === "move" ? "walk" : step === "climb" ? "climbing athletics" : step === "swim" ? "swimming athletics" : ""),
        detail: "No action · " + sheet.movementSpent + " ft spent"
      });
    }
    list.push({ id: "help-attack", name: "Help with an attack", terms: "distract enemy advantage allies",
      detail: "Action · Distract an enemy within 5 feet" });
    list.push({ id: "help-check", name: "Help with a check", terms: "assist skill tool ally advantage",
      detail: "Action · Choose an ally and a proficiency" });
    list.push({ id: "ready-attack", name: "Ready Attack", readyAttack: "declare",
      detail: "Action · Choose a trigger now, weapon and target later" });
    if (sheet.readied.some(plan => plan.response === "attack")) {
      list.push({ id: "use-attack", name: "Use readied Attack", readyAttack: "respond",
        detail: "Reaction · Choose attack and target", terms: "release attack react" });
    }
  }
  for (const hold of sheet.handHolds ?? []) {
    for (const skill of ["Athletics", "Acrobatics"]) {
      list.push({ id: "escape/" + hold.startedAt + "/" + skill, name: "Escape Arcane Hand · " + skill,
        detail: hold.name + " · Action · DC " + hold.dc, terms: "grapple escape bigby " + skill,
        path: "repeat/" + skill.toLowerCase(),
        params: { confirmed: "true", startedAt: hold.startedAt, revision: hold.revision } });
    }
  }
  for (const cast of sheet.timedCasts ?? []) {
    list.push({ id: "dismiss-timed/" + cast.castId, name: "Dismiss " + cast.name,
      terms: "end spell " + cast.recipients.join(" "), detail: timedCastDetail(cast),
      reason: cast.blocked ? "Cannot dismiss a spell while Incapacitated" : undefined,
      path: "dismiss-timed-cast", params: { castId: cast.castId } });
  }
  const ongoing = sheet.activeConcentration;
  if (ongoing?.movementSpell) list.push({id: "end-movement/" + ongoing.movementSpell.startedAt,
    name: "End " + ongoing.spellName, terms: "end concentration dismiss",
    detail: ongoing.movementSpell.remaining + " rounds left · No action",
    path: "movement-spell/end", params: {startedAt: ongoing.movementSpell.startedAt}});
  if (ongoing?.repeatedAttack) list.push({ id: "repeat/" + ongoing.repeatedAttack.castKey,
    name: "Repeat " + ongoing.spellName, terms: "attack move strike end concentration" + (ongoing.repeatedAttack.hand ? " Repeat Arcane Hand command crush release grasping forceful interposing clenched fist" : ongoing.spellId === "mordenkainenSSword" ? " Repeat Arcane Sword" : ""),
    detail: (ongoing.repeatedAttack.moveFeet ? "Bonus Action" : "Magic action") + " · No new slot" });
  if (missingPreparation(sheet)) list.push({ id: "dismiss", name: "End " + sheet.activeConcentration?.spellName,
    detail: "Original preparation missing", terms: "let go release concentration" });
  if (sheet.heldSpell) list.push({ id: "release", release: true,
    name: "Release " + sheet.activeConcentration?.spellName, detail: "Reaction · Choose targets now" });
  for (const attack of sheet.attacks) {
    if (sequence && attack.flurryEligible) list.push({id: "flurry/attack/" + attack.id, attack,
      name: "Flurry · Damage", terms: "flurry of blows damage", ...sequence});
    list.push({ id: "attack/" + attack.id, name: attack.name, attack,
      detail: [attack.bonusStrike ? "Attack or Bonus Action" : attack.activationLabel, attack.attackRangeLabel, attack.damageDie, attack.damageTypeLabel].filter(Boolean).join(" · "),
      terms: (attack.bonusStrike ? "bonus unarmed strike " : "") + "attack " + attack.name + " hit weapon damage " + attack.abilityLabel +
        (attack.weaponAttackOptions?.some(o => o.label.includes("Martial Arts")) ? " martial arts dexterity" : ""),
      reason: attack.available ? undefined : attack.unavailableReason ?? "Unavailable" });
  }
  for (const spell of sheet.spells) {
    const source = sheet.resources.find(r => r.resource === spell.resourceId);
    const hasSlots = spell.controls.castOptions.length > 0;
    const block = sheet.spellParts.some(p => p.castKey === spell.castKey) && !sheet.speechless ? undefined : spell.castBlock;
    if (turnId && spell.canHold) list.push({
      id: "ready/" + spell.castKey, name: "Ready " + spell.nameLabel, ready: spell, reason: spell.castBlock,
      detail: spell.sourceLabel + " · Cast now, choose targets on release", terms: "hold spell"
    });
    if (spell.repeatedAttack?.optionalOpening) list.push({ id: "place/" + spell.castKey, spell,
      name: "Place " + spell.nameLabel, reason: spell.castBlock, terms: "cast skip attack", detail: spell.castingTimeLabel + " · No attack · " + spell.sourceLabel });
    const weapon = sheet.activeConcentration?.conjuredWeapon;
    const wielding = weapon?.castKey === spell.castKey;
    const live = spell.conjuredWeapon || spell.controls.actions.length || spell.controls.castOptions.some(o => o.actions.length);
    list.push({ id: "spell/" + spell.castKey, name: spell.nameLabel, spell,
      detail: wielding ? (weapon.present ? "Strike · Magic action" : "Evoke again · Bonus Action")
        : [spell.level ? "Level " + spell.level : "Cantrip", spell.sourceLabel, spell.castingTimeLabel].filter(Boolean).join(" · "),
      terms: (spell.id === "bigbySHand" ? "Arcane Hand clenched fist forceful grasping interposing " : spell.id === "mordenkainenSSword" ? "Arcane Sword " : "") + "spell cast " + spell.nameLabel + " " + spell.schoolLabel
        + (wielding ? " strike release let go evoke end concentration" : spell.conjuredWeapon ? " evoke" : ""),
      reason: wielding ? undefined : block || (spell.conjuredWeapon ? undefined : !live ? "Use sheet" : spell.controls.requiresSpellSlot && !hasSlots ? "No slots"
        : source && !source.currentUses && !(hasSlots && spell.controls.allowsFreeCast) ? "No uses left" : undefined) });
  }
  for (const a of sheet.abilities) {
    const pool = sheet.resources.find(r => r.resource === a.resourceId);
    const buttons = (a.rollActions ?? []).map(r => ({ key: r.id, label: r.nameLabel }));
    for (const c of a.controls) {
      if (c.kind === "boundWeaponAttack" && c.attackId) buttons.push({ key: c.attackId, label: c.label });
    }
    if (!buttons.length) {
      list.push({ id: "ability/" + a.id, name: a.name, reason: "Use sheet", description: a.description,
        detail: [a.source, a.activationLabel].filter(Boolean).join(" · "), terms: "feature ability" });
    }
    for (const b of buttons) {
      list.push({ id: "ability/" + a.id + "/" + b.key, name: a.name,
        detail: [b.label, a.activationLabel, pool && pool.currentUses + "/" + pool.maxUses + " left"].filter(Boolean).join(" · "),
        terms: "feature ability " + a.source,
        attack: a.controls.some(c => c.kind === "boundWeaponAttack" && c.attackId === b.key)
          ? sheet.attacks.find(weapon => weapon.id === b.key) : undefined,
        reason: pool && !pool.currentUses ? "No uses left" : undefined,
        path: "abilities/" + encode(a.id) + "/rolls/" + encode(b.key) });
    }
  }
  for (const feature of sheet.features) {
    if (feature.mechanics?.fallReactionReduction || sheet.abilities.some(a => a.id === feature.id)) continue;
    list.push({ id: "feature/" + feature.id, name: feature.name, description: feature.description, reason: "Use sheet",
      detail: [feature.source, feature.activationLabel].filter(Boolean).join(" · "), terms: "feature" });
  }
  for (const resource of sheet.resources) {
    if (!["featureUse", "inspiration", "itemCharge"].includes(resource.kind)
      || sheet.abilities.some(a => a.resourceId === resource.resource)
      || sheet.features.some(f => f.name === resource.name)) continue;
    list.push({ id: "resource/" + resource.id, name: resource.name, description: resource.description,
      detail: resource.currentUses + "/" + resource.maxUses + " left · " + resource.activationLabel,
      reason: "Use sheet", terms: "resource" });
  }
  if (sheet.travelChecks) {
    const {terrain, revision, checks} = sheet.travelChecks;
    for (const [task, dc] of Object.entries(checks)) {
      const skill = task === "Search" ? "perception" : "survival";
      const terms = task === "Navigate" ? "navigation map wayfinding" : task === "Forage" ? "foraging food" : "hidden";
      list.push({ id: "journey/" + task, name: task + " · " + terrain,
        reason: sheet.unaware && skill === "perception" ? "Unaware of surroundings" : undefined,
        detail: "Wisdom (" + cleanName(skill) + ") · DC " + dc, terms: "travel " + terms + " " + skill,
        path: "rolls/ability-check", params: {ability:"wisdom", skill, travelTask:task, revision} });
    }
  }
  for (const skill of sheet.skills) {
    list.push({ id: "skill/" + skill.name, name: cleanName(skill.name), check: true,
      reason: sheet.unaware && skill.name === "perception" ? "Unaware of surroundings" : undefined,
      detail: shortAbilityName(skill.ability) + " · Skill check " + formatSigned(skill.modifier),
      terms: skill.name === "survival" ? "wisdom map wayfinding" : skill.ability, path: "rolls/ability-check", params: { skill: skill.name, ability: skill.ability } });
  }
  for (const save of sheet.savingThrows) {
    const name = cleanName(save.ability);
    list.push({ id: "check/" + save.ability, name: name + " check", check: true,
      detail: "Ability " + formatSigned(sheet.abilityModifiers[save.ability]), terms: shortAbilityName(save.ability) + (save.ability === "strength" ? " check crowbar leverage" : " check"),
      path: "rolls/ability-check", params: { ability: save.ability } });
    list.push({ id: "save/" + save.ability, name: name + " save", check: true,
      detail: "Saving throw " + formatSigned(save.modifier), terms: shortAbilityName(save.ability) + " save",
      path: "rolls/saving-throw", params: { ability: save.ability } });
  }
  for (const tool of sheet.checkTools) {
    if (tool.tasks.length && sheet.kind === TokenKind.CHARACTER) list.push({
      id: "utilize/" + tool.id, name: "Utilize · " + tool.name, utilize: tool,
      detail: tool.tasks.map(t => t.description).join(" · "),
      terms: "fast hands " + (tool.ability === "strength" ? "crowbar leverage " : "") +
        tool.tasks.flatMap(t => [t.description, ...(t.work?.choices ?? [])]).join(" ")
    });
    list.push({ id: "tool/" + tool.id, name: tool.name, check: true, terms: "tool check",
      detail: cleanName(tool.ability) + " · " + (tool.trained ? "Trained" : "Untrained"),
      path: "rolls/ability-check", params: { ability: tool.ability, tool: tool.id } });
  }
  if (sheet.kind === TokenKind.CHARACTER) list.push({
    id: "first-aid", name: "First aid", terms: "help medicine stabilize stabilise dying wake knockout",
    detail: "Action · DC 10 Wisdom (Medicine) to stabilize or end a knockout"
  });
  return list;
}

function score(entry: Action, term: string) {
  if (!term) return 0;
  const name = compact(entry.name);
  if (name === term) return 0;
  if (name.startsWith(term)) return 1;
  if (name.includes(term)) return 2;
  const aliases = [entry.terms || "", entry.detail, entry.name.split(/\s+/).map(w => w[0]).join("")];
  if (aliases.some(alias => compact(alias).includes(term))) return 3;
  // Match abbreviations in order, e.g. "fbl" for Fireball.
  let next = 0;
  for (const char of name) if (char === term[next]) next++;
  return next === term.length ? 4 : Infinity;
}

function readList(key: string): string[] {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? "[]");
    return Array.isArray(value) ? value.filter(id => typeof id === "string") : [];
  } catch { return []; }
}

function writeList(key: string, value: string[]) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* Private browsing */ }
}

export function timedCastDetail(cast: NonNullable<CharacterSheet["timedCasts"]>[number]) {
  const targets = cast.recipients.join(", ") || "No visible recipients";
  return cast.rounds + (cast.rounds === 1 ? " round" : " rounds") + " left · " + targets;
}

type OpenRequest = {
  abilityKey?: string;
  boundWeapon?: string;
  choice?: number;
  query?: string;
  sheetId: string;
  attackId?: string;
  weaponOption?: string;
  bonusStrike?: boolean;
  castKey?: string;
  cost?: string;
  quicken?: boolean;
};

export function openQuickAction(detail: OpenRequest) {
  window.dispatchEvent(new CustomEvent("quick-action", { detail }));
}

export function QuickBar(props: Props) {
  const { sheet, disabled } = props;
  const launcher = useRef<HTMLInputElement>(null);
  const [request, open] = useState<OpenRequest>();
  useEffect(() => {
    const onOpen = (event: Event) => {
      const detail = (event as CustomEvent<OpenRequest>).detail;
      if (detail?.sheetId === sheet.id && !disabled) open(detail);
      else open(undefined);
    };
    const shortcut = (event: KeyboardEvent) => {
      if (disabled || event.defaultPrevented || event.key !== "/" || event.altKey || event.metaKey || event.ctrlKey ||
          document.querySelector("dialog[open]:not(.sheet-popup), .encounter-setup") ||
          (event.target instanceof Element && event.target.closest("input, textarea, select, [contenteditable]"))) return;
      const first = document.querySelector<HTMLInputElement>(".quick-launch:enabled");
      const currentCard = event.target instanceof Element && event.target.closest(".sheet-card");
      const preferred = currentCard && currentCard.querySelector(".quick-launch:enabled");
      if (launcher.current && (preferred || first) === launcher.current) {
        event.preventDefault();
        openQuickAction({ sheetId: sheet.id });
      }
    };
    window.addEventListener("quick-action", onOpen);
    window.addEventListener("keydown", shortcut);
    return () => {
      window.removeEventListener("quick-action", onOpen);
      window.removeEventListener("keydown", shortcut);
    };
  }, [sheet.id, disabled]);

  if (request) return <Palette {...props} request={request} close={() => open(undefined)} />;

  const search = (query = "") => openQuickAction({ sheetId: sheet.id, query });
  return <span className="quick-search">
    <input className="quick-launch card-search" ref={launcher} type="search" autoComplete="off"
      aria-label={"Search actions for " + sheet.name} placeholder="Quick search…" disabled={disabled}
      aria-keyshortcuts="/" aria-haspopup="listbox"
      onClick={() => search()}
      onKeyDown={event => {
        if (event.key === "ArrowDown" || event.key === "Enter" || event.key === "/") {
          event.preventDefault();
          search();
        }
      }}
      onChange={event => search(event.currentTarget.value)} />
    <kbd aria-hidden="true">/</kbd>
  </span>;
}

function Palette(props: Props & { request: OpenRequest; close: () => void }) {
  const { roomId, sheet, playerKey, request, close } = props;
  const key = JSON.stringify(["quick-actions", roomId, playerKey, sheet.id]);
  const dialog = useRef<HTMLDialogElement>(null);
  const dropdown = useRef<HTMLDivElement>(null);
  const sheetField = useRef<HTMLDivElement>(null);
  const listId = useId();
  const [pinned, setPinned] = useState(() => readList(key + "pins"));
  const [recent] = useState(() => readList(key + "recent"));
  const [query, setQuery] = useState(request.query ?? "");
  const [cursor, setCursor] = useState(0);
  const [active, choose] = useState(request.attackId ? "attack/" + request.attackId
    : request.castKey ? "spell/" + request.castKey : request.abilityKey ?? "");
  const catalog = useMemo(() => actions(sheet, playerKey === "dm", props.turnId, props.encounter), [sheet, playerKey, props.turnId, props.encounter]);
  const [text, ...mentions] = query.split("@");
  const term = compact(text);
  const bonusStrike = request.bonusStrike || term.startsWith("bonus");
  const results = catalog.map(entry => ({ entry, rank: score(entry, term) }))
    .filter(r => Number.isFinite(r.rank))
    .sort((a, b) => a.rank - b.rank || Number(pinned.includes(b.entry.id)) - Number(pinned.includes(a.entry.id))
      || recent.indexOf(b.entry.id) - recent.indexOf(a.entry.id)
      || Number(!!a.entry.reason) - Number(!!b.entry.reason));
  const focused = Math.min(cursor, results.length - 1);
  const selected = catalog.find(x => x.id === active);

  const sheetSearch = !props.inline && !active;
  // Intercept Escape before the browser can cancel the surrounding sheet dialog.
  useLayoutEffect(() => {
    if (!props.inline && !sheetSearch) {
      dialog.current?.showModal();
      return;
    }
    const cancel = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || document.querySelector("dialog:modal:not(.sheet-popup)")) return;
      event.preventDefault();
      close();
    };
    window.addEventListener("keydown", cancel);
    return () => window.removeEventListener("keydown", cancel);
  }, [props.inline, sheetSearch, close]);
  useEffect(() => {
    (sheetField.current ?? dialog.current)?.querySelector<HTMLElement>("[data-initial]")?.focus();
  }, [active]);
  useEffect(() => {
    document.getElementById(listId + "-" + focused)?.scrollIntoView({ block: "nearest" });
  }, [listId, focused]);

  useLayoutEffect(() => {
    if (active) return;
    const anchor = (sheetField.current ?? dialog.current)!;
    const list = dropdown.current!;
    function place() {
      const rect = anchor.getBoundingClientRect();
      const below = window.innerHeight - rect.bottom - 12;
      const above = rect.top - 12;
      const up = below < 240 && above > below;
      const width = Math.min(Math.max(rect.width, 330), window.innerWidth - 24);
      Object.assign(list.style, {
        width: width + "px",
        left: Math.max(12, Math.min(rect.left, window.innerWidth - width - 12)) + "px",
        top: up ? "auto" : rect.bottom + 4 + "px",
        bottom: up ? window.innerHeight - rect.top + 4 + "px" : "auto",
        maxHeight: Math.min(up ? above : below, 345) + "px"
      });
    }
    const outside = (event: PointerEvent) => {
      if (!(event.target instanceof Element) || anchor.contains(event.target)) return;
      close();
    };
    place();
    window.addEventListener("scroll", place, true);
    window.addEventListener("resize", place);
    document.addEventListener("pointerdown", outside);
    return () => {
      window.removeEventListener("scroll", place, true);
      window.removeEventListener("resize", place);
      document.removeEventListener("pointerdown", outside);
    };
  }, [active, props.inline, close]);

  function remember() {
    if (selected && !selected.release) writeList(key + "recent", [...recent.filter(id => id !== selected.id).slice(-5), selected.id]);
    close();
  }
  const content = <>
    {active && <header>
      <button type="button" onClick={() => choose("")}>← Back</button>
      <strong>{sheet.name}</strong>
      <button type="button" aria-label="Close quick actions" onClick={close}>✕</button>
    </header>}
    {selected?.reason && (selected.spell?.castBlock === selected.reason || selected.ready?.castBlock === selected.reason)
      ? <p role="status">{selected.name} · {selected.reason}</p>
      : selected?.id === "step-wind" && props.encounter
      ? <StepWind {...props} key={sheet.id + props.turnId} encounter={props.encounter} done={remember}
          review={playerKey !== "dm" && props.policy === "approval"}
          targetedReview={playerKey !== "dm" && props.policy !== "automatic"} disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "direct-mount" && props.encounter
      ? <DirectMount {...props} key={props.turnId} encounter={props.encounter} done={remember}
          review={playerKey !== "dm" && props.policy === "approval"} disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "ride" && props.encounter
      ? <RidingControl key={selected.id + props.turnId} {...props} encounter={props.encounter}
          review={playerKey !== "dm" && props.policy !== "automatic"} disabled={props.disabled || props.loadingTurn} done={remember} />
      : selected?.id === "extinguish"
      ? <Burning {...props} key={sheet.burning} done={remember} canAct={!props.encounter || canTakeAction(props.encounter, sheet.id)}
          review={playerKey !== "dm" && props.policy === "approval"} disabled={props.disabled || props.loadingTurn} />
      : selected?.strike
      ? <UnarmedActions {...props} key={selected.id + props.turnId} quick={selected.strike} bonusStrike={bonusStrike} flurryStrike={selected.flurryStrike} done={remember}
          mentions={mentions} review={playerKey !== "dm" && props.policy !== "automatic"} disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "load"
      ? <LoadControl {...props} key={sheet.load?.revision} review={playerKey !== "dm" && props.policy === "approval"}
          disabled={props.disabled || props.loadingTurn} done={remember} />
      : selected?.id === "fall"
      ? <FallControl key={selected.id + props.turnId} {...props} review={playerKey !== "dm" && props.policy === "approval"}
          disabled={props.disabled || props.loadingTurn} done={remember} />
      : selected?.id === "recover-ammunition"
      ? <RecoverAmmunition key={sheet.ammunitionFight} {...props} done={remember} />
      : selected?.item
      ? <ItemActivation key={selected.id + props.turnId} {...props} item={selected.item} mentions={mentions} done={remember}
          review={playerKey !== "dm" && props.policy !== "automatic"} disabled={props.disabled || props.loadingTurn} />
      : selected?.utilize
      ? <Utilize {...props} tool={selected.utilize} done={remember}
          review={playerKey !== "dm" && (props.policy === "approval" || (props.policy === "adjudication" && selected.utilize.requiresSample))}
          disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "tinderbox"
      ? <Tinderbox {...props} done={remember} review={playerKey !== "dm" && props.policy !== "automatic"}
          disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "lighting"
      ? <Lighting {...props} key={props.turnId} done={remember} review={playerKey !== "dm" && props.policy === "approval"}
          disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "pour-oil"
      ? <PourOil {...props} key={props.turnId} done={remember} review={playerKey !== "dm" && props.policy !== "automatic"}
          disabled={props.disabled || props.loadingTurn} />
      : selected?.gear
      ? <Flask {...props} gear={selected.gear} key={selected.gear + props.turnId} mentions={mentions} done={remember}
          review={playerKey !== "dm" && props.policy !== "automatic"} disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "improvised"
      ? <Improvised key={selected.id + props.turnId} {...props} mentions={mentions} done={remember}
          disabled={props.disabled || props.loadingTurn} />
      : selected?.id === "influence"
      ? <Influence key={selected.id + props.turnId} {...props} done={remember} />
      : selected?.id === "hide" || selected?.id === "find-hidden"
      ? <Hiding key={selected.id + props.turnId} {...props} search={selected.id === "find-hidden"}
          review={playerKey !== "dm" && props.policy !== "automatic"} done={remember} />
      : selected?.id === "first-aid"
      ? <FirstAid key={selected.id + props.turnId} {...props} review={playerKey !== "dm" && props.policy !== "automatic"} done={remember} />
      : (selected?.id === "help-check" || selected?.id === "help-attack") && props.encounter
      ? <HelpControl attack={selected.id === "help-attack"} key={selected.id + props.turnId} {...props} encounter={props.encounter}
          review={playerKey !== "dm" && props.policy !== "automatic"} done={remember} />
      : selected?.step && props.encounter
      ? <TravelControl {...props} participants={props.encounter.participantStates} key={selected.id + props.turnId} initial={selected.step}
          disabled={props.disabled || props.loadingTurn || props.encounter.status !== "active"}
          review={playerKey !== "dm" && props.policy === "approval"} done={remember} />
      : selected?.readyAttack && props.encounter
      ? <ReadyControl key={selected.id + props.turnId} {...props} encounter={props.encounter} quick={selected.readyAttack}
          review={playerKey !== "dm" && props.policy === "approval"} done={remember} />
      : selected?.id.startsWith("repeat/") ? <RepeatedAttack {...props} mentions={mentions} done={remember}
          review={playerKey !== "dm" && props.policy !== "automatic"}
          key={[props.turnId, sheet.activeConcentration?.repeatedAttack?.startedAt, sheet.activeConcentration?.repeatedAttack?.revision].join("/")} />
      : selected?.id === "dismiss" ? <ConjuredWeapon {...props} done={remember} />
      : selected?.spell && (selected.spell.conjuredWeapon || selected.id.startsWith("place/")) ? <QuickWeapon key={selected.id + props.turnId} {...props}
          spell={selected.spell} mentions={mentions} done={remember} />
      : selected?.ready ? <QuickHold key={selected.id + props.turnId} {...props} spell={selected.ready} done={remember} />
      : selected?.release ? <ReleaseSpell key={sheet.heldSpell?.id + ":" + props.turnId} {...props} done={remember}
          canReact={props.encounter?.status === "active" && !!props.encounter.participantStates
            .find(p => p.participantId === sheet.id)?.resources.some(r => r.resource === "reaction" && r.current > 0)} />
      : active ? selected ? <Composer {...props} request={{...request, bonusStrike}} entry={selected} mentions={mentions} done={remember} />
      : <p>This action is no longer on the sheet.</p>
      : <>
        <input className="card-search" data-initial role="combobox" autoComplete="off" aria-label="Find an action"
          aria-expanded aria-controls={listId} aria-activedescendant={focused >= 0 ? listId + "-" + focused : undefined}
          value={query} placeholder="Attack, spell, skill or save…"
          onChange={e => { setQuery(e.target.value); setCursor(0); }}
          onKeyDown={e => {
            if (e.nativeEvent.isComposing || !results.length) return;
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              setCursor((focused + (e.key === "ArrowUp" ? -1 : 1) + results.length) % results.length);
            } else if (e.key === "Enter") {
              e.preventDefault();
              choose(results[focused].entry.id);
            }
          }} />
        <div ref={dropdown} className="quick-options">
        <RemainingAttacks participant={props.encounter?.participantStates.find(p => p.participantId === sheet.id)} />
        <small>↑ ↓ Browse · Enter to choose · Add @name to suggest targets</small>
        <div role="listbox" id={listId} aria-label="Matching actions" className="quick-list">
          {!results.length && <p>No actions found. Try part of a name.</p>}
          {results.map(({ entry }, i) => {
            const favorite = pinned.includes(entry.id);
            return <div key={entry.id} className="quick-row">
              <button type="button" role="option" aria-selected={focused === i} id={listId + "-" + i}
                onClick={() => choose(entry.id)}>
                <span>{entry.name}{!favorite && recent.includes(entry.id) && <small> · Recent</small>}</span>
                <small>{entry.detail}{entry.reason && " · " + entry.reason}</small>
              </button>
              <button type="button" aria-label={"Favorite " + entry.name} aria-pressed={favorite}
                onClick={() => {
                  const next = favorite ? pinned.filter(id => id !== entry.id) : [...pinned, entry.id];
                  setPinned(next);
                  writeList(key + "pins", next);
                }}>{favorite ? "★" : "☆"}</button>
            </div>;
          })}
        </div>
        </div>
      </>}
  </>;
  if (sheetSearch) return <div ref={sheetField} className="quick-dialog quick-dropdown">{content}</div>;
  const palette = <dialog open={props.inline || undefined} className="quick-dialog" ref={dialog} aria-label={"Quick action for " + sheet.name}
    onCancel={close} onClick={event => event.stopPropagation()}>
    {content}
  </dialog>;
  if (active && props.inline && props.dock) return <>
    <span className="card-search current-action">{selected?.name ?? "Quick action"}</span>
    {createPortal(palette, props.dock)}
  </>;
  return palette;
}

function castingKey(spell: Spell, payment: Payment | undefined, quicken: boolean) {
  return (payment?.pactSlot ? "pact-" : "") + (quicken && spell.quickened ? spell.quickened.key : spell.castKey);
}

function composerRequest(entry: Action, payment: Payment | undefined, effect: number, choice: number | undefined,
                         part: number, quicken: boolean, weapon: string | undefined, dc: string) {
  const { attack, spell } = entry;
  if (attack && entry.path) return { path: entry.path, params: { weaponOption: weapon } };
  if (attack) return { path: "rolls/attack", params: { attackId: attack.id, weaponOption: weapon } };
  if (!spell) return { path: entry.path, params: { ...entry.params, difficultyClass: dc ? Number(dc) : undefined } };

  const action = (payment?.actions ?? spell.controls.actions)[effect];
  if (!action) return { path: undefined, params: {} };
  const casts = castingKey(spell, payment, quicken);
  if (spell.repeatedAttack?.opening) return {
    path: "repeat/open", params: { castKey: casts, spellSlotLevel: payment?.slotLevel, confirmed: true }
  };
  const endpoint = {
    temporaryHitPoints: "temporary-hit-points", boundWeaponAttack: "weapon-attack", boundWeaponEffect: "effect",
    attack: "attack", damage: "damage", healing: "healing", effect: "effect",
  }[action.kind];
  return {
    path: "spells/" + encode(casts) + "/rolls/" + endpoint,
    params: {
      spellSlotLevel: action.kind === "boundWeaponAttack" ? undefined : payment?.slotLevel,
      effectIndex: action.effectIndex, choiceIndex: choice, equipmentInstanceId: action.attackId,
      instanceIndex: action.instanceCount > 1 ? part : undefined
    }
  };
}

function Composer(props: Props & { request: OpenRequest; entry: Action; mentions: string[]; done: () => void; close: () => void }) {
  const { sheet, sheets, entry, playerKey, turnId, encounter, disabled, mentions } = props;
  const { spell, attack } = entry;
  const [hearing, setHearing] = useState(false);
  const sight = useSight(sheet);
  const perception = entry.id === "skill/perception" || entry.id === "journey/Search";
  const equipment = useCheckEquipment(sheet, entry.id === "skill/survival" || entry.id === "journey/Navigate" ? "map" :
    entry.path === "rolls/ability-check" && entry.params?.ability === "strength" ? "crowbar" : undefined, "Skill check");
  const preset = props.request;
  const [strikeTiming, changeTiming] = useState(entry.flurryStrike ?? (preset.bonusStrike && attack?.bonusStrike ? "bonus" : "attack"));
  const timing = strikeParams(strikeTiming);
  const participant = encounter?.participantStates.find(p => p.participantId === sheet.id);
  const usedSlot = participant?.interactionUsages.some(u => u.resource === "spellSlot" && u.turnId === turnId);
  const spellResource = spell && sheet.resources.find(r => r.resource === spell.resourceId);
  const payments = spell?.controls.castOptions ?? [];
  const parts = sheet.spellParts.filter(p => p.castKey === spell?.castKey);
  const free = spell?.controls.allowsFreeCast;
  const paidCosts = new Set(parts.map(slotKey));
  const [cost, selectCost] = useState(() => {
    if (spell && preset.castKey === spell.castKey && preset.cost !== undefined) return preset.cost;
    if (parts.length) return slotKey(parts[0]);
    if (free && spellResource?.currentUses) return "0";
    return payments.length ? slotKey(payments[0]) : "";
  });
  const payment = payments.find(p => slotKey(p) === cost);
  const buttons = payment?.actions ?? spell?.controls.actions ?? [];
  const [effect, selectEffect] = useState(() => preset.castKey === spell?.castKey && preset.boundWeapon
    ? Math.max(0, buttons.findIndex(b => b.attackId === preset.boundWeapon)) : 0);
  const [choice, selectChoice] = useState<number | undefined>(preset.castKey === spell?.castKey ? preset.choice : undefined);
  const button = buttons[effect];
  const choiceIndex = choice ?? button?.choices[0]?.index;
  const paid = parts.find(p => slotKey(p) === cost && p.effectIndex === (button?.effectIndex ?? 0)
    && p.choiceIndex === (choiceIndex ?? 0));
  const [instance, selectInstance] = useState<number>();
  const part = instance ?? paid?.remaining[0] ?? 0;
  const [quicken, setQuicken] = useState(!!spell && preset.castKey === spell.castKey && !!preset.quicken);
  const canQuicken = spell?.quickened && !parts.length && (!encounter || (encounter.currentParticipantId === sheet.id
    && !participant?.castLevelledSpell && participant?.resources.some(r => r.resource === "bonusAction" && r.current > 0)))
    && sheet.resources.some(r => r.resource === spell.quickened?.resource && r.currentUses >= spell.quickened.amount);
  const [weapon, selectWeapon] = useState(
    attack?.weaponAttackOptions?.find(o => (preset.attackId === attack.id || preset.abilityKey === entry.id) && o.id === preset.weaponOption)?.id
      ?? attack?.weaponAttackOptions?.[0]?.id
  );
  const [dc, setDc] = useState("");
  const [intent, setIntent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const spellAttack = !!button?.attackRange || button?.kind === "attack" || button?.kind === "boundWeaponAttack";
  const visibility = useSightReview();
  const reaction = spell?.targeting.reactionGroup;
  const group = spell?.targeting.willingTouchesPerLevel ? {
    maximum: 1 + spell.targeting.willingTouchesPerLevel * ((payment?.slotLevel ?? spell.level) - spell.level),
    recipients: "willing creatures"
  } : reaction;
  const [trigger, setTrigger] = useState("");
  const multi = !!group || (!!spell && !spellAttack && spell.targeting.area.shape !== "none");
  const [mode, selectMode] = useState<HandMode>("fist");
  const hand = spell?.id === "bigbySHand";
  const interpose = hand && mode === "interpose";
  const boundId = button?.kind === "boundWeaponAttack" ? button.attackId : undefined;
  const ammunition = attack?.ammunition ?? sheet.attacks.find(a => a.id === boundId)?.ammunition;
  const bounds = attack?.weaponRanges?.[weapon ?? ""] ??
    (boundId ? sheet.attacks.find(a => a.id === boundId)?.weaponRanges?.[""] : undefined);
  const reach = !bounds && (attack?.reachFeet ?? sheet.attacks.find(a => a.id === boundId)?.reachFeet);
  const hasTargets = !interpose && (!!bounds || !!attack || (!!spell && (spellAttack || multi || spell.targeting.rangeType !== "self")));
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  const [targets, pick] = useState(() => {
    const matches = mentions.flatMap(mention => {
      const hits = creatures.filter(s => compact(s.name) === compact(mention));
      return hits.length === 1 ? [hits[0].id] : [];
    });
    return hasTargets && (multi || matches.length <= 1) ? [...new Set(matches)] : [];
  });

  const [feet, setFeet] = useState("");
  const remote = !!spell?.repeatedAttack?.opening;
  const [confirmedTarget, confirmTarget] = useState("");
  const [manual, setManual] = useState(false);
  const canAllocate = spell?.mechanics?.readyDartsBlockedBy && button?.kind === "damage" && !parts.length;
  const volley = canAllocate && !manual;
  const { path, params } = composerRequest(entry, payment, effect, choiceIndex, part, quicken, weapon, dc);
  const endingMovement = entry.path === "movement-spell/end";
  const dismissing = entry.path === "dismiss-timed-cast" || endingMovement;
  const [components, confirmComponents] = useState(false);
  const [dashMode, setDashMode] = useState("speed");
  const movementDash = entry.id === "spell-move/dash" || entry.id.startsWith("flee/");
  const chooseDash = spell?.movementSpell?.openingDash || movementDash;
  const rates = [{mode:"speed", feet:sheet.speed}, ...sheet.specialSpeeds];
  const canReviewSight = !!targets.length && !group && !volley && (!!attack || spellAttack || (hand && mode === "fist"))
    && (!hand || mode === "fist");
  const reviewSight = canReviewSight && visibility.requested;
  const review = reviewSight || !dismissing && entry.path !== "flurry/end" && playerKey !== "dm" && (props.policy === "approval" ||
    (props.policy === "adjudication" && (hasTargets || hand || entry.id.startsWith("escape/"))));
  const requiredConfirmation = group ? JSON.stringify([trigger, targets, turnId, cost]) : interpose ? "interpose" : targets[0];
  const invalid = entry.reason || sight.invalid || (hearing && sheet.unaware && "Unaware of surroundings") ||
    (spell?.movementSpell && !components && "Confirm the spell components") ||
    (chooseDash && !rates.some(rate => rate.mode === dashMode) && "Choose an available speed") ||
    ((attack || boundId || group || dismissing || spell?.movementSpell || entry.path === "movement") && props.loadingTurn && "Loading the current turn…") ||
    (reaction && encounter && !participant?.resources.some(r => r.resource === "reaction" && r.current > 0) && "No Reaction available") ||
    (reaction && !creatures.some(s => s.id === trigger) && "Choose the triggering creature") ||
    (group && (!targets.length || targets.length > group.maximum) && `Choose 1 to ${group.maximum} ${group.recipients}`) ||
    (group && confirmedTarget !== requiredConfirmation && (reaction ? "Confirm the trigger and recipients" : "Confirm willingness and touch")) ||
    (timing.flurryStrike && (!targets.length || timing.flurryStrike !== flurryKey(sheet)) && "Choose a target for the current Flurry strike") ||
    (equipment.invalid && "Choose current equipment and confirm its use") ||
    (reach && targets.length && feet && rangeError([reach, reach], feet)) ||
    (bounds && (!targets.length ? "Choose a target for the ranged attack" : rangeError(bounds, feet))) ||
    (remote && (!requiredConfirmation || requiredConfirmation !== confirmedTarget || props.loadingTurn) && "Choose a creature and confirm placement") ||
    (disabled && "Finish the pending decision before declaring another action") ||
    (spell && !payment && (spell.controls.requiresSpellSlot || (free && (cost !== "0" || !spellResource?.currentUses))) && "Choose an available payment") ||
    (parts.length && !paidCosts.has(cost) && "Finish the paid cast first") ||
    (payment && usedSlot && !paid && "Spell slot already spent this turn") ||
    (spell && spell.level > 0 && participant?.usedQuickenedSpell && !paid && "Quickened Spell already used this turn") ||
    (quicken && !canQuicken && "Quickened Spell unavailable") ||
    (paid && !paid.remaining.includes(part) && "Already used this part") ||
    (!volley && targets.some(id => !creatures.some(s => s.id === id)) && "A target left. Review your selection.") ||
    (!volley && targets.length > 0 && !multi && (!hasTargets || targets.length > 1) && "Review your target selection");
  const isFallback = entry.reason === "Use sheet";

  async function submit() {
    if (!path || disabled || invalid || busy) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encode(props.roomId)}/sheet/${encode(sheet.id)}/${path}`, {
        playerKey, turnId, ...timing, ...params, ...equipment.params, requiresHearing: (entry.path === "rolls/ability-check" && hearing) || undefined,
        ...(entry.path === "rolls/ability-check" ? sight.params(perception) : {}), distanceFeet: bounds || (reach && targets.length && feet) ? Number(feet) : undefined, hand: hand ? mode : undefined,
        ...(spell?.movementSpell ? { componentsConfirmed: components, dashMode: chooseDash ? dashMode : undefined } : {}),
        ...(movementDash ? {mode: dashMode} : {}),
        ...(group ? { triggerId: reaction ? trigger : undefined, confirmed: true } : {}),
        reviewSight: reviewSight || undefined, targets: targets.length ? JSON.stringify(targets) : undefined, intent: intent.trim() || undefined
      });
    } catch (reason) {
      let message = "Could not declare that action. Check your turn and available resources.";
      if (reason instanceof Error) {
        try {
          const { detail } = JSON.parse(reason.message);
          if (typeof detail === "string") message = detail;
        } catch { /* Network failure */ }
      }
      setError(message);
      setBusy(false);
      return;
    }
    props.done();
    await props.reload();
  }

  const Container = volley ? "div" : "form";
  return <Container onSubmit={volley ? undefined : event => { event.preventDefault(); void submit(); }}>
    <h3>{entry.name}</h3>
    <small>{entry.detail}</small>
    {endingMovement && <p>End Concentration. Actions already taken last through the turn.</p>}
    {dismissing && !endingMovement && <p>End this casting for every remaining recipient. Other castings keep their own timers. No action required.</p>}
    {spell && <p>{spell.targeting.summary} · {spell.componentsLabel.join(", ")}
      {spell.concentration && " · Concentration"}</p>}
    {button?.attackRange === "melee" && <p>Melee spell attack · {spell?.targeting.attackNote ?? "Confirm reach at the table."}</p>}
    {spell?.mechanics?.hitDefense && !isFallback && spell.description && <p>{spell.description}</p>}
    {spell?.mechanics?.hitDefense && turnId && <DefenseHint />}
    {isFallback ? <>
      <p>{entry.description || spell?.description || "Use the character sheet for this action’s special rules or triggers."}</p>
      <button type="button" onClick={() => { props.close(); props.onOpenSheet?.(); }}>
        {props.onOpenSheet ? "Open sheet" : "Return to sheet"}
      </button>
    </> : <>
      <fieldset disabled={busy || disabled || (remote && props.loadingTurn)}>
        {equipment.control}
        {spell?.mechanics?.compulsoryDash && <p>Confirm the 30-foot Cone and components. On a failed save, resolve dropped items at the table. Frightened targets must Dash and flee unless trapped.</p>}
        {spell?.movementSpell && <>
          <p>{spell.movementSpell.summary} Concentration · Up to 10 minutes.</p>
          <label><input type="checkbox" checked={components} onChange={e => confirmComponents(e.target.checked)} />
            I confirm the verbal and somatic components.</label>
        </>}
        {chooseDash && <label>Dash speed
          <select value={dashMode} onChange={e => setDashMode(e.target.value)}>
            {rates.map(rate => <option key={rate.mode} value={rate.mode}>{rate.mode} · {rate.feet} ft</option>)}
          </select>
        </label>}
        {entry.path === "rolls/ability-check" && <HearingCheck sheet={sheet} checked={hearing} change={setHearing} />}
        {entry.path === "rolls/ability-check" && <SightCheck sheet={sheet} sight={sight} perception={perception} />}
        {entry.check && <label>Difficulty class (optional)
          <input type="number" inputMode="numeric" placeholder="No DC" value={dc} min={0}
            data-initial onChange={e => setDc(e.target.value)} />
        </label>}
        {(attack?.bonusStrike || attack?.flurryEligible) && !entry.path && <StrikeCost
          sheet={sheet} timing={strikeTiming} change={changeTiming} bonus={attack.bonusStrike} flurry={attack.flurryEligible} />}
        {attack?.weaponAttackOptions && attack.weaponAttackOptions.length > 1 && <label>Attack option
          <select value={weapon} onChange={e => { selectWeapon(e.target.value); setFeet(""); }}>
            {attack.weaponAttackOptions.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
          </select>
        </label>}
        {(payments.length > 0 || free) && <label>Casting cost
          <select value={cost} disabled={paidCosts.size === 1} onChange={e => {
            if (group) confirmTarget("");
            selectCost(e.target.value);
            selectEffect(0);
            selectChoice(undefined);
            selectInstance(undefined);
          }}>
            {cost !== "0" && !payment && <option value={cost} disabled>Selected slot unavailable</option>}
            {free && <option value="0" disabled={!!parts.length ? !paidCosts.has("0") : !spellResource?.currentUses}>Free cast · {spellResource?.currentUses ?? 0} left</option>}
            {payments.map(p => {
              const pool = sheet.resources.find(r => r.spellSlotLevel === p.slotLevel && (r.resource === "pactMagicSlots") === p.pactSlot);
              const continuing = parts.some(part => slotKey(part) === slotKey(p));
              return <option value={slotKey(p)} key={slotKey(p)} disabled={parts.length ? !continuing : usedSlot}>
                {p.pactSlot ? "Pact Magic" : "Slot"} · Level {p.slotLevel} · {continuing ? "Paid" : (pool?.currentUses ?? 0) + " left"}
              </option>;
            })}
          </select>
        </label>}
        {spell?.quickened && !parts.length && <label><input type="checkbox" disabled={!canQuicken && !quicken}
          checked={quicken} onChange={e => setQuicken(e.target.checked)} />
          Quickened Spell · {spell.quickened.amount} Sorcery Points</label>}
        {buttons.length > 1 && <label>Effect
          <select value={effect} onChange={e => { selectEffect(Number(e.target.value)); selectChoice(undefined); selectInstance(undefined); setFeet(""); }}>
            {buttons.map((action, index) => <option key={index} value={index}>{action.label}</option>)}
          </select>
        </label>}
        {!!button?.choices.length && <label>Choice
          <select value={choiceIndex} onChange={e => { selectChoice(Number(e.target.value)); selectInstance(undefined); }}>
            {button.choices.map(c => <option key={c.index} value={c.index}>{c.label}</option>)}
          </select>
        </label>}
        {canAllocate && <label><input type="checkbox" checked={manual} onChange={e => setManual(e.target.checked)} />
          Roll one dart at a time with the DM</label>}
        {!volley && spell?.mechanics?.readyDartsBlockedBy && <ManualDartHint />}
        {!volley && button && button.instanceCount > 1 && <label>{button.label}
          <select value={part} onChange={e => selectInstance(Number(e.target.value))}>
            {Array.from({ length: button.instanceCount }, (_, i) =>
              <option key={i} value={i} disabled={!!paid && !paid.remaining.includes(i)}>{i + 1}</option>)}
          </select>
        </label>}
        {hand && <HandChoice mode={mode} select={value => { selectMode(value); pick([]); confirmTarget(""); }} />}
        {reaction && <label>{reaction.trigger}
          <select value={trigger} onChange={e => { setTrigger(e.target.value); confirmTarget(""); }}>
            <option value="">Choose the trigger</option>
            {creatures.map(s => <option key={s.id} value={s.id}>{s.name}{s.id === sheet.id ? " (self)" : ""}</option>)}
          </select>
        </label>}
        {group && <small>Choose up to {group.maximum} {group.recipients}. {reaction
          ? "The trigger can be left out. " + reaction.requirements
          : "You can include yourself."}</small>}
        {!group && !volley && hasTargets && <small>Check range, clear path, required sight and cover at the table.
          {multi && " Describe the origin and include everyone affected, even allies."}</small>}
        {canReviewSight && visibility.control}
        {remote && props.loadingTurn && <small role="status">Loading the current turn…</small>}
        {!volley && hasTargets && !(remote && props.loadingTurn) && <Targets multi={multi} creatures={creatures} ids={targets} pick={ids => { pick(ids); confirmTarget(""); setFeet(""); }} mentions={mentions} />}
        {group && <label><input type="checkbox" disabled={props.loadingTurn || (!!reaction && !trigger) || !targets.length || targets.length > group.maximum}
          checked={confirmedTarget === requiredConfirmation}
          onChange={e => confirmTarget(e.target.checked ? requiredConfirmation : "")} />
          {reaction ? <>I confirm the casting requirements, the trigger{trigger !== sheet.id && " in sight"} and clear paths to all {targets.length} recipients.
            All are within {spell?.targeting.distanceFeet} ft.</>
            : "I confirm the components, willingness, touch and a clear path to each recipient."}
        </label>}
        {!!reach && targets.length > 0 && <MeleeReach limit={reach} value={feet} change={setFeet} />}
        {ammunition && <small>{ammunition}</small>}
        {bounds && <WeaponRange underwater={sheet.underwater} bounds={bounds} value={feet} change={setFeet} />}
        {remote && <label><input type="checkbox" disabled={!requiredConfirmation}
          checked={!!confirmedTarget && confirmedTarget === requiredConfirmation}
          onChange={e => confirmTarget(e.target.checked ? requiredConfirmation : "")} />
          {hand ? "I confirm the components, placement, movement and effect requirements."
            : "I confirm the components, placement and target within 5 feet."}
        </label>}
        {!volley && review && <label>Intent (optional)
          <input data-initial={!hasTargets && !entry.check ? "" : undefined} value={intent} onChange={e => setIntent(e.target.value)} maxLength={160}
            placeholder="Describe what you want to do…" />
        </label>}
      </fieldset>
      {!group && !volley && !remote && !bounds && !timing.flurryStrike && hasTargets && !targets.length && <small>Leave targets empty for the DM to assign the roll.</small>}
      {review && <small>The DM will review your declaration before it resolves.</small>}
      {(invalid || error) && <small role="alert">{invalid || error}</small>}
      {volley ? <DartVolley key={[spell.castKey, cost, quicken, turnId, button.instanceCount].join("/")}
        {...props} spell={spell} count={button.instanceCount} initial={targets} slot={payment?.slotLevel}
        castKey={castingKey(spell, payment, quicken)}
        review={review} disabled={disabled || !!invalid} />
      : <button type="submit" disabled={busy || disabled || !!invalid || !path} className="quick-submit">
        {busy ? "Sending…" : endingMovement ? "End Concentration" : dismissing ? "Dismiss casting" : review ? "Send to DM" : props.inline && targets.length ? "Confirm action · " + targets.length + (targets.length === 1 ? " target" : " targets") : "Declare action"}
      </button>}
    </>}
  </Container>;
}

function QuickHold(props: Props & { spell: Spell; done: () => void }) {
  const { spell, sheet, encounter } = props;
  const { castOptions, allowsFreeCast, requiresSpellSlot } = spell.controls;
  const [cost, setCost] = useState(allowsFreeCast || !castOptions.length ? "" : slotKey(castOptions[0]));
  const payment = castOptions.find(p => slotKey(p) === cost);
  const participant = encounter?.participantStates.find(p => p.participantId === sheet.id);
  const free = !spell.resourceId || sheet.resources.some(r => r.resource === spell.resourceId && r.currentUses > 0);
  const available = !!participant && encounter?.currentParticipantId === sheet.id && encounter.status === "active"
    && (participant.resources.some(r => r.resource === "action" && r.current > 0)
      || participant.allowances.some(a => a.resource === "action" && a.amount > 0 &&
        (!a.allowedCategories.length || a.allowedCategories.includes("magic"))))
    && !(spell.level && participant.usedQuickenedSpell)
    && (cost ? !!payment && !participant.interactionUsages.some(u => u.resource === "spellSlot" && u.turnId === props.turnId) : !requiresSpellSlot && free);
  return <>
    <h3>Ready {spell.nameLabel}</h3>
    {castOptions.length > 0 && <label>Casting cost
      <select value={cost} onChange={e => setCost(e.target.value)}>
        {allowsFreeCast && <option value="">Free cast</option>}
        {castOptions.map(p => <option key={slotKey(p)} value={slotKey(p)}>
          {p.pactSlot ? "Pact Magic · " : ""}L{p.slotLevel}
        </option>)}
      </select>
    </label>}
    {!available && <p>Check your turn, action and casting resources.</p>}
    <HoldSpell key={cost} {...props} name={spell.nameLabel} canCast={available} slot={payment?.slotLevel}
      protection={!!spell.protection} castKey={(payment?.pactSlot ? "pact-" : "") + spell.castKey} />
  </>;
}

function QuickWeapon(props: Props & { spell: Spell; mentions: string[]; done: () => void }) {
  const { spell, sheet, playerKey, policy } = props;
  const { castOptions, allowsFreeCast, requiresSpellSlot } = spell.controls;
  const [cost, select] = useState(allowsFreeCast || !castOptions.length ? "" : slotKey(castOptions[0]));
  const payment = castOptions.find(p => slotKey(p) === cost);
  const state = sheet.activeConcentration?.conjuredWeapon;
  const placing = !!spell.repeatedAttack?.moveFeet;
  const active = !placing && state?.castKey === spell.castKey;
  const free = !spell.resourceId || sheet.resources.some(r => r.resource === spell.resourceId && r.currentUses > 0);
  const available = cost ? !!payment : !requiresSpellSlot && free;
  return <>
    {!active && castOptions.length > 0 && <label>Casting cost
      <select value={cost} disabled={props.loadingTurn} onChange={e => select(e.target.value)}>
        {allowsFreeCast && <option value="">Free cast</option>}
        {castOptions.map(p => <option key={slotKey(p)} value={slotKey(p)}>
          {p.pactSlot ? "Pact Magic · " : ""}L{p.slotLevel}
        </option>)}
      </select>
    </label>}
    {!active && !available && <small>No casting resources available.</small>}
    {placing ? <RepeatedAttack {...props} key={cost} disabled={props.disabled || !available}
      placement={{ spell, castKey: castingKey(spell, payment, false), slot: payment?.slotLevel }}
      review={playerKey !== "dm" && policy !== "automatic"} /> :
    <ConjuredWeapon key={[cost, state?.startedAt, state?.revision].join("/")} {...props}
      review={playerKey !== "dm" && policy !== "automatic"} reviewCast={playerKey !== "dm" && policy === "approval"}
      canCast={available} slot={payment?.slotLevel} castKey={(payment?.pactSlot ? "pact-" : "") + spell.castKey} />}
  </>;
}
