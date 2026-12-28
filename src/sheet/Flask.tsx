import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { Targets } from "./Targets";

export const thrownGear = {
  flask: {id: "alchemistsFire", path: "alchemists-fire", name: "Alchemist’s Fire", unit: "flask", target: "Flask target",
    effect: "deals 1d4 Fire and starts Burning", terms: "flask alchemists fire burning grenade readied attack"},
  holyWater: {id: "holyWater", path: "holy-water", name: "Holy Water", unit: "flask", target: "Holy Water target",
    effect: "deals 2d8 Radiant only to Fiends and Undead", terms: "holy water flask radiant fiend undead readied attack"},
  oil: {id: "oil", path: "oil", name: "Oil", unit: "flask", target: "Oil target",
    effect: "coats the target for 1 minute. Fire damage triggers +5 Fire before defenses", terms: "oil flask coat douse fire readied attack"},
  acid: {id: "acid", path: "acid", name: "Acid", unit: "vial", target: "Acid target",
    effect: "deals 2d6 Acid", terms: "acid vial readied attack"}
};
export type Gear = keyof typeof thrownGear;

export function flasks(sheet: CharacterSheet, gear: Gear) {
  return sheet.equipment.filter(i => i.definitionId === thrownGear[gear].id && i.quantity > 0 && i.slot === "carried");
}

type Props = MarkContext & {
  sheet: CharacterSheet;
  gear: Gear;
  encounter?: EncounterState | null;
  review: boolean;
  done?: () => void;
  mentions?: string[];
};

export function Flask(props: Props) {
  const timing = props.sheet.readied.filter(p => p.response === "attack").map(p => p.id).join(",");
  return <ThrowForm key={timing} {...props} />;
}

function ThrowForm({ gear, roomId, playerKey, sheet, sheets, disabled, turnId, encounter, review, reload, done, mentions }: Props) {
  const [ids, pick] = useState<string[]>([]);
  const [feet, setFeet] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  const [confirmed, confirm] = useState(false);
  const plans = sheet.readied.filter(p => p.response === "attack");
  const state = encounter?.participantStates.find(p => p.participantId === sheet.id);
  const attack = !encounter || (encounter.status === "active" && encounter.currentParticipantId === sheet.id && state &&
    (state.activeActions.some(a => a.key.kind === "attackAction" && a.remainingParts > 0) ||
      state.resources.some(r => r.resource === "action" && r.current > 0) ||
      state.allowances.some(a => a.resource === "action" && a.amount > 0 &&
        (!a.allowedCategories.length || a.allowedCategories.includes("attack")))));
  const [plan, setPlan] = useState(attack ? "" : plans[0]?.id ?? "");
  const spec = thrownGear[gear];
  const item = flasks(sheet, gear)[0];
  if (!item) return null;
  const available = plan ? plans.some(p => p.id === plan) && state?.resources.some(r => r.resource === "reaction" && r.current > 0) : attack;
  const targets = sheets.filter(s => s.kind === TokenKind.CHARACTER &&
    (!plan || encounter?.participants.some(p => p.participantId === s.id)));
  const target = targets.find(s => s.id === ids[0]);
  const distance = Number(feet);
  const valid = confirmed && target && feet !== "" && Number.isInteger(distance) && distance >= 0 && distance <= 20;
  function select(next: string[]) {
    pick(next);
    setFeet(next[0] === sheet.id ? "0" : "");
    confirm(false);
    show("");
  }
  async function submit() {
    if (!target || !valid || !available) return;
    setBusy(true);
    try {
      const result = await postJson<{proposal?: object}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/${spec.path}`,
        {playerKey, turnId}, {item: item.id, quantity: item.quantity, target: target.id, feet: distance,
          confirmed, readied: plan || undefined, finished: !!plan});
      select([]);
      show(result.proposal ? "Sent to the DM." : "Throw declared.");
      done?.();
    } catch {
      show(`Check your free hand, path, ${spec.unit}, turn and remaining attacks.`);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  // Card buttons live outside the fieldset and would otherwise accept ignored clicks.
  if (done && (disabled || busy)) return <small role="status">{busy ? "Submitting throw…" : "Waiting for the current turn…"}</small>;
  const form = <fieldset className="roll-action-buttons" disabled={disabled || busy}>
    <legend>Throw {spec.name}</legend>
    <small>Spend one {spec.unit} and one attack. A failed Dexterity save {spec.effect}.</small>
    {plans.length > 0 && <label>Attack timing <select value={plan} onChange={e => { setPlan(e.target.value); confirm(false); }}>
      <option value="">Attack on my turn</option>
      {plans.map(p => <option key={p.id} value={p.id}>Reaction · {p.trigger}</option>)}
    </select></label>}
    {!available ? <small>No attack available for this timing.</small> : <>
      {done ? <Targets multi={false} creatures={targets} ids={ids} pick={select} mentions={mentions ?? []} /> :
        <label>{spec.target} <select value={ids[0] ?? ""} onChange={e => select([e.target.value])}>
          <option value="">Choose a character</option>
          {targets.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select></label>}
      {target && <>
        <label>Distance in feet <input type="number" min={0} max={20} value={feet} disabled={target.id === sheet.id}
          onChange={e => {setFeet(e.target.value); confirm(false);}} /></label>
        <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
          {plan && "The trigger just finished. "}I have the {spec.unit} ready, a free hand and {gear === "oil" ? "a known target and clear path" : "a clear view and path"} within 20 feet.</label>
      </>}
      <button type="button" disabled={!valid} onClick={() => submit()}>{review && !plan ? "Send to DM" : "Confirm throw"}</button>
    </>}
    {message && <small role="status">{message}</small>}
  </fieldset>;
  return done ? form : <details><summary>Throw {spec.name}</summary>{form}</details>;
}
