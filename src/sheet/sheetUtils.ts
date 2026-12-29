import { TokenKind, D20TestType, RollResolutionMode, SheetSectionType } from "../types";
import type {
  CharacterSheet,
  EquipmentSlot,
  RollLogEntry,
  RollPayload,
  Token
} from "../types";

export function characterLabel(sheet: CharacterSheet, sheets: CharacterSheet[]) {
  const duplicate = sheet.kind === TokenKind.CHARACTER && sheets.some(other =>
    other.kind === TokenKind.CHARACTER && other.id !== sheet.id && other.name === sheet.name);
  return duplicate ? sheet.name + " (" + sheet.id + ")" : sheet.name;
}

export function rollMatchesSource(roll: RollPayload, section: SheetSectionType, sourceId: string) {
  return roll.source.section === section && roll.source.sourceId === sourceId;
}

export function rollMatchesSourceAction(roll: RollPayload, section: SheetSectionType, sourceId: string, actionId: string) {
  return rollMatchesSource(roll, section, sourceId) && roll.source.actionId === actionId;
}

export type ResolvedCard = { id: string; roll: RollPayload; targets: string[]; hitPointsLost?: number };

export function cardResolvedRolls(sheet: CharacterSheet, rollHistory: RollLogEntry[], clearedCardRollIds: Set<string>, pending: RollPayload[]) {
  // Shift-drag keeps the original live. Group area results under the shared
  // damage roll, but retain target-specific attack dice after interruptions.
  const live = new Set(pending.map(r => r.id));
  const cards = new Map<string, ResolvedCard>();
  for (let i = rollHistory.length - 1; i >= 0; i--) {
    const { id, roll, resolution, cardCleared } = rollHistory[i];
    if (cardCleared || !resolution || roll.tokenId !== sheet.tokenId || live.has(roll.id) || clearedCardRollIds.has(id)) continue;
    const self = resolution.targetSheetId === sheet.id &&
      (roll.resolution === RollResolutionMode.HEAL_SELF || roll.resolution === RollResolutionMode.APPLY_TEMPORARY_HIT_POINTS);
    const attack = resolution.roll.d20TestType === D20TestType.ATTACK_ROLL ||
      resolution.roll.resolution === RollResolutionMode.ATTACK_VS_ARMOR_CLASS;
    // A spell can trigger a separate attack in its response rolls.
    if (roll.containsAttack && !attack) continue;
    if (!self && !attack && roll.resolution !== RollResolutionMode.APPLY_DAMAGE) continue;
    const key = attack ? resolution.id : roll.id;
    const card = cards.get(key);
    if (card) {
      card.targets.unshift(resolution.targetName);
      card.roll = roll;
    } else if (cards.size < 2) {
      cards.set(key, { id, roll: resolution.roll, targets: [resolution.targetName], hitPointsLost: resolution.hitPointsLost });
    }
  }
  return [...cards.values()];
}

export function hasDamageDefenses(sheet: CharacterSheet) {
  return sheet.damageResistances.length > 0 || sheet.damageVulnerabilities.length > 0 || sheet.damageImmunities.length > 0;
}

export function formatHp(hp: CharacterSheet["hp"]) {
  return `${hp.current + hp.temporary}/${hp.max}`;
}

export function normalizeIdentity(value: string) {
  return value.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

export function canControlToken(token: Token, playerKey: string, isDm: boolean) {
  return isDm || token.owner === playerKey;
}

export function canRollSheet(sheet: CharacterSheet, playerKey: string, isDm: boolean) {
  return isDm || sheet.owner === playerKey;
}

export function formatSigned(value: number) {
  return value >= 0 ? `+${value}` : String(value);
}

export function equipmentSlotOptions(item: CharacterSheet["equipment"][number]): EquipmentSlot[] {
  return item.validSlots;
}

export function hasPurseCoins(sheet: CharacterSheet) {
  return sheet.purse.gold > 0 || sheet.purse.silver > 0 || sheet.purse.copper > 0;
}

export function shortAbilityName(ability: string) {
  return ability.slice(0, 3).toUpperCase();
}

export function cleanName(identifier: string) {
  return identifier.replace(/([A-Z])/g, " $1").replace(/[-_]/g, " ").replace(/\b\w/g, (match) => match.toUpperCase()).trim();
}

export function formatPlayerName(playerKey: string, tokens: Token[] = []) {
  if (playerKey === "dm") return "DM";
  return tokens.find((token) => token.kind === "character" && token.owner === playerKey)?.name
    ?? playerKey.replace("-", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}
