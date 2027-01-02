import { Die } from "./Die";
import type { ResolvedCard } from "./sheetUtils";
import { rulingLabel } from "./Circumstance";
import { D20TestType, RollLogEntryType, RollResolutionMode } from "../types";
import type { CharacterSheet, RollLogEntry, RollPayload } from "../types";

function rollKind(roll: RollPayload) {
  if (roll.d20TestType === D20TestType.SAVING_THROW) return "Saving throw";
  if (roll.d20TestType === D20TestType.ATTACK_ROLL || roll.resolution === RollResolutionMode.ATTACK_VS_ARMOR_CLASS) return "Attack";
  if (roll.resolution === RollResolutionMode.APPLY_DAMAGE || roll.damageComponents?.length || roll.damageType) return "Damage";
}

function RollIcon({ kind }: { kind?: ReturnType<typeof rollKind> }) {
  if (!kind) return null;
  return <svg className="roll-icon" viewBox="0 0 24 24" width="20" height="20" role="img" aria-label={kind}
    stroke="currentColor" fill="none" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <title>{kind}</title>
    {kind === "Saving throw" ?
      <path d="M12 2 21 5.5V11c0 5-3.8 8.7-9 11-5.2-2.3-9-6-9-11V5.5Z"
        strokeWidth="2" fill="currentColor" fillOpacity=".16" /> : kind === "Attack" ? <>
      <path d="M3 3l4 1 12 13-2 2L4 7Zm11 16 5-5m-1 4 4 4"/>
      <path d="M14 8l3-4 4-1-1 4-4 4M9 14l-3 4-2-2 3-4m-4 2 6 6m-4-3-3 4"/>
    </> : <>
      <path d="m12 2 2 6 6-4-3 6 6 2-6 2 3 6-6-3-2 6-2-6-6 3 3-6-6-2 6-2-3-6 6 4Z"/>
      <circle cx="12" cy="12" r="1.5" fill="currentColor"/>
    </>}
  </svg>;
}

function TestOutcome({ roll }: { roll: RollPayload }) {
  if (roll.attackHit != null) {
    return <b className={roll.attackHit ? "roll-success" : "roll-failure"}>
      {roll.attackHit ? roll.criticalHit ? "Critical hit" : "Hit" : "Miss"}
    </b>;
  }
  if (roll.testSucceeded == null) return null;
  return <b className={roll.testSucceeded ? "roll-success" : "roll-failure"}>
    {roll.testSucceeded ? "Success" : "Failure"}
  </b>;
}

function DieTotal({ roll }: { roll: Pick<RollPayload, "diceType" | "dice" | "total"> }) {
  return <span className="die-badge" data-die={roll.dice.length ? roll.diceType : undefined}>
    {roll.dice.length > 0 && <Die type={roll.diceType} />}
    <strong className={String(roll.total).length > 2 ? "wide-total" : undefined}>{roll.total}</strong>
  </span>;
}

function resolvedDamage(roll: RollPayload) {
  return (roll.damageComponents ?? []).filter((_, i) => roll.resolvedDamageIndices?.includes(i) ?? roll.attackHit);
}

function AttackDamage({ roll, hitPointsLost }: { roll: RollPayload; hitPointsLost?: number }) {
  const components = resolvedDamage(roll);
  return <>
    {components.map((component, i) => (
      <div key={i} className="attack-damage">
        <DieTotal roll={component} />
        <span className="roll-main">
          <strong><RollIcon kind="Damage" />{component.damageTypeLabel ?? cleanName(component.damageType)} damage</strong>
          <small className="roll-calculation">{rollComponentMathText(component)} = {component.total}</small>
        </span>
      </div>
    ))}
    {hitPointsLost != null && (hitPointsLost > 0 || components.length > 0) &&
      <span className="hp-lost" title="Includes temporary HP">{hitPointsLost} HP lost</span>}
  </>;
}

export function RollCard({
  compact = false,
  targets,
  hitPointsLost,
  roll,
  draggable,
  onDragEnd,
  onDragStart
}: {
  compact?: boolean;
  hitPointsLost?: number;
  targets?: ResolvedCard["targets"];
  roll: RollPayload;
  roller: CharacterSheet | undefined;
  draggable: boolean;
  onDragEnd: () => void;
  onDragStart: (preserveRoll: boolean) => void;
}) {
  const kind = rollKind(roll);
  const rollParentLabel = roll.sourceLabel && roll.sourceLabel !== roll.label ? roll.sourceLabel : roll.source.sectionLabel;

  return (
    <li
      className={["roll-card", draggable ? "draggable" : "", compact ? "compact" : ""].filter(Boolean).join(" ")}
      draggable={draggable}
      onPointerDown={(event) => {
        if (!draggable || !event.shiftKey || event.button !== 0) return;
        event.preventDefault();
        event.stopPropagation();
        const source = event.currentTarget;
        const rect = source.getBoundingClientRect();
        const pointerOffsetX = event.clientX - rect.left;
        const pointerOffsetY = event.clientY - rect.top;
        const ghost = source.cloneNode(true) as HTMLElement;
        ghost.classList.add("roll-pointer-ghost");
        ghost.style.width = `${rect.width}px`;
        ghost.style.left = "0";
        ghost.style.top = "0";
        document.body.appendChild(ghost);
        onDragStart(true);

        const moveGhost = (clientX: number, clientY: number) => {
          ghost.style.transform = `translate(${clientX - pointerOffsetX}px, ${clientY - pointerOffsetY}px)`;
        };
        const handlePointerMove = (moveEvent: PointerEvent) => moveGhost(moveEvent.clientX, moveEvent.clientY);
        const handlePointerUp = (upEvent: PointerEvent) => {
          window.removeEventListener("pointermove", handlePointerMove);
          ghost.remove();
          onDragEnd();
          const target = document.elementFromPoint(upEvent.clientX, upEvent.clientY)?.closest<HTMLElement>("[data-roll-drop-sheet-id]");
          if (!target?.dataset.rollDropSheetId) return;
          window.dispatchEvent(new CustomEvent("roll-card-shift-drop", { detail: { rollId: roll.id, targetSheetId: target.dataset.rollDropSheetId } }));
        };
        moveGhost(event.clientX, event.clientY);
        window.addEventListener("pointermove", handlePointerMove);
        window.addEventListener("pointerup", handlePointerUp, { once: true });
      }}
      onDragEnd={(event) => {
        event.currentTarget.classList.remove("drag-source-hidden");
        onDragEnd();
      }}
      onDragStart={(event) => {
        const element = event.currentTarget;
        event.dataTransfer.effectAllowed = "copy";
        event.dataTransfer.setData("text/plain", roll.id);
        onDragStart(event.shiftKey);
        window.requestAnimationFrame(() => element.classList.add("drag-source-hidden"));
      }}
    >
      {!roll.automaticCheckFailure && !roll.voluntarySaveFailure && !roll.automaticMiss && !(roll.automaticSaveFailure && !roll.dice.length) && <DieTotal roll={roll} />}
      <span className="roll-main">
        <strong><RollIcon kind={kind} />{roll.label}{kind === "Attack" && !/attack/i.test(roll.label) ? " · Attack" : ""}</strong>
        {roll.circumstance && <small>DM ruling · {rulingLabel(roll.circumstance)}</small>}
        {!(targets && kind === "Attack" && rollParentLabel === "Attacks") &&
          <small>{kind !== "Attack" && rollDamageTypeLabel(roll) ? `${rollParentLabel} · ${rollDamageTypeLabel(roll)}` : rollParentLabel}</small>}
        {compact && <TestOutcome roll={roll} />}
        {compact && (kind === "Attack" || kind === "Damage") && <small className="roll-calculation">
          {rollMathText(roll)}
        </small>}
        {targets && kind && <span className="roll-targets">Target{targets.length > 1 ? "s" : ""} · {targets.join(", ")}</span>}
      </span>
      {compact && kind === "Attack" && <AttackDamage roll={roll} hitPointsLost={hitPointsLost} />}
      {!compact && <span className="roll-total roll-result-number">{rollMathText(roll)} <TestOutcome roll={roll} /></span>}
    </li>
  );
}

export function RollLogRow({ entry, roller, latest }: { latest: boolean; entry: RollLogEntry; roller: CharacterSheet | undefined }) {
  const roll = entry.roll;
  const displayRoll = entry.resolution?.roll ?? roll;
  const actor = roller?.name ?? formatPlayerName(roll.roller);
  const isBlocked = entry.entryType === RollLogEntryType.ROLL_BLOCKED;
  const isLogOnly = roll.source.actionId === "log";
  const replacementText = displayRoll.dieReplacements?.length
    ? displayRoll.dieReplacements.map((die) => ` · ${die.sourceResourceLabel ?? "Reroll"} ${die.original} → ${die.replacement}`).join("")
    : "";

  return (
    <li className="roll-log-row" aria-current={latest || undefined}>
      <time dateTime={logEntryDate(entry).toISOString()}>{formatLogTime(entry)}</time>
      <span>
        {!isBlocked && !isLogOnly && <RollIcon kind={rollKind(displayRoll)} />}
        <strong>{roll.sourceLabel}</strong> {actor} · {displayRoll.label}
        {!isBlocked && !isLogOnly && <>
          {" "}<span className="roll-result-number">{rollMathText(displayRoll, true)} <TestOutcome roll={displayRoll} /></span>
          {replacementText}
          {entry.resolution?.responseRolls?.map((response, i) => <span key={response.id + i}>
            {" · "}<RollIcon kind={rollKind(response)} />{response.label} {rollMathText(response, true)}
            {" "}<TestOutcome roll={response} />
            {response.dieReplacements?.map(d => ` (${d.original} → ${d.replacement})`).join("")}
          </span>)}
        </>}
        {entry.resolution && <> · {entry.resolution.outcome} to {entry.resolution.targetName}</>}
        {displayRoll.resourcesSpent
          ? displayRoll.resourcesSpent.map((resource) => ` · ${resource.label} ${resource.current}/${resource.maximum}`).join("")
          : ""}
      </span>
    </li>
  );
}

export function InlineRolls({
  pendingRolls,
  resolvedRolls = [],
  roller,
  rollDraggable,
  onDragRollEnd,
  onDragRollStart
}: {
  pendingRolls: RollPayload[];
  resolvedRolls?: ResolvedCard[];
  roller: CharacterSheet;
  rollDraggable: boolean;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
}) {
  if (pendingRolls.length === 0 && resolvedRolls.length === 0) return null;

  return (
    <div className="inline-rolls">
      {pendingRolls.map((pendingRoll) => (
        <RollCard
          key={pendingRoll.id}
          roll={pendingRoll}
          roller={roller}
          draggable={rollDraggable && isTargetableRoll(pendingRoll)}
          compact
          onDragEnd={onDragRollEnd}
          onDragStart={(preserveRoll) => onDragRollStart(pendingRoll.id, preserveRoll)}
        />
      ))}
      {resolvedRolls.map((entry) => (
        <RollCard
          key={entry.id}
          roll={entry.roll}
          targets={entry.targets}
          hitPointsLost={entry.hitPointsLost}
          roller={roller}
          draggable={false}
          compact
          onDragEnd={onDragRollEnd}
          onDragStart={() => undefined}
        />
      ))}
    </div>
  );
}

export function isTargetableRoll(roll: RollPayload | undefined) {
  if (!roll) return false;
  if ([
    RollResolutionMode.ATTACK_VS_ARMOR_CLASS,
    RollResolutionMode.APPLY_DAMAGE,
    RollResolutionMode.HEAL_SELF,
    RollResolutionMode.APPLY_TEMPORARY_HIT_POINTS,
  ].includes(roll.resolution)) {
    return true;
  }
  return Boolean((roll.damageSavingThrow && roll.damageSaveDc) || roll.pendingEffect !== undefined);
}

function rollMathText(roll: RollPayload, log = false) {
  if (roll.automaticCheckFailure || roll.voluntarySaveFailure || roll.automaticMiss || (roll.automaticSaveFailure && !roll.dice.length)) return "No dice rolled";
  const advantageText = rollAdvantageText(roll);
  const dice = rollDieText(roll);
  const modifierParts = (roll.modifierBreakdown ?? []).filter((part) => part.value !== 0);
  const modifiers = modifierParts.length
    ? modifierParts.map((part) => `${part.value >= 0 ? "+" : "-"} ${part.source} (${Math.abs(part.value)})`).join(" ")
    : formatSigned(roll.modifier);
  if (rollKind(roll) === "Attack") {
    const attack = `${dice} ${modifiers} = ${roll.total}${advantageText}`;
    if (!log) return attack;
    const damage = resolvedDamage(roll).map(c =>
      `${c.damageTypeLabel ?? cleanName(c.damageType)} damage ${rollComponentMathText(c)} = ${c.total}`);
    return [attack, ...damage].join(" · ");
  }
  if (roll.damageComponents?.length) {
    const components = roll.damageComponents
      .map((component) => `${component.damageTypeLabel ?? cleanName(component.damageType)} ${rollComponentMathText(component)}`)
      .join(" + ");
    return `${components} = ${roll.total}${advantageText}`;
  }
  return `${dice} ${modifiers} = ${roll.total}${advantageText}`;
}

function rollAdvantageText(roll: RollPayload) {
  const advantageReasons = [
    ...(roll.advantageConditionsLabel ?? []),
    ...(roll.toolAdvantage ? ["skill and tool proficiency"] : []),
  ];
  const disadvantageReasons = [
    ...(roll.disadvantageConditionsLabel ?? []),
    ...(roll.disadvantageSourcesLabel ?? []),
  ];
  const parts = [
    advantageReasons.length ? `Advantage from ${advantageReasons.join(", ")}` : "",
    disadvantageReasons.length ? `Disadvantage from ${disadvantageReasons.join(", ")}` : "",
    advantageReasons.length && disadvantageReasons.length ? "Advantage and Disadvantage cancel" : "",
  ].filter(Boolean);
  return parts.length ? ` (${parts.join(" · ")})` : "";
}

function rollComponentMathText(component: NonNullable<RollPayload["damageComponents"]>[number]) {
  const modifierParts = (component.modifierBreakdown ?? []).filter((part) => part.value !== 0);
  const modifiers = modifierParts.length
    ? ` ${modifierParts.map((part) => `${part.value >= 0 ? "+" : "-"} ${part.source} (${Math.abs(part.value)})`).join(" ")}`
    : component.modifier !== 0 ? ` ${formatSigned(component.modifier)}` : "";
  return `${component.dice.length ? component.dice.join("+") : "Fixed"}${modifiers}`;
}

function rollDamageTypeLabel(roll: RollPayload) {
  if (roll.damageComponents?.length) {
    return roll.damageComponents.map((component) => component.damageTypeLabel ?? cleanName(component.damageType)).join(" + ");
  }
  return roll.damageTypeLabel ?? "";
}

function rollDieText(roll: RollPayload) {
  if (roll.dice.length === 2 && roll.die === "2d20kh1") return `${roll.dice.join(", ")} keep ${Math.max(...roll.dice)}`;
  if (roll.dice.length === 2 && roll.die === "2d20kl1") return `${roll.dice.join(", ")} keep ${Math.min(...roll.dice)}`;
  return roll.dice.length ? roll.dice.join("+") : "Fixed";
}

function formatLogTime(entry: RollLogEntry) {
  return logEntryDate(entry).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" });
}

function logEntryDate(entry: RollLogEntry) {
  return new Date(Math.floor(entry.createdAt / 1_000_000));
}

function formatPlayerName(playerKey: string) {
  if (playerKey === "dm") return "DM";
  return playerKey.replace("-", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatSigned(value: number) {
  return value >= 0 ? `+${value}` : String(value);
}

function cleanName(identifier: string) {
  return identifier.replace(/([A-Z])/g, " $1").replace(/[-_]/g, " ").replace(/\b\w/g, (match) => match.toUpperCase()).trim();
}
