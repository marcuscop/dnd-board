import { useEffect, useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";
import { Targets } from "./Targets";

type Mode = "melee" | "throw" | "shoot";
type Choice = { id: string; label: string };
type Options = { damage: Choice[]; weapons: (Choice & { mode: Mode; normal?: number; maximum: number })[] };

function ObjectFields({mode, change, opportunity}: {mode: Mode; change: (m: Mode) => void; opportunity?: boolean}) {
  return <>
    <label>Object or misused weapon <input name="objectName" data-initial required maxLength={60}
      placeholder="Table leg, thrown sword, bow used as a club" /></label>
    {!opportunity && <label>Use object <select name="objectMode" value={mode} onChange={e => change(e.target.value as Mode)}>
      <option value="melee">Strike in melee</option>
      <option value="throw">Throw</option>
      <option value="shoot">Shoot as a ranged weapon equivalent</option>
    </select></label>}
  </>;
}

export function Improvised({roomId, playerKey, sheet, sheets, turnId, disabled, reload, done, mentions = []}:
  MarkContext & {sheet: CharacterSheet; done?: () => void; mentions?: string[]}) {
  const [mode, change] = useState<Mode>("melee");
  const [ids, pick] = useState<string[]>([]);
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const creatures = sheets.filter(s => s.id !== sheet.id && (s.kind === TokenKind.CHARACTER || s.tradeOpen != null));
  const target = creatures.find(s => ids.includes(s.id));
  return <form onSubmit={async e => {
    e.preventDefault();
    if (!target) return;
    const data = new FormData(e.currentTarget);
    fail(""); wait(true);
    try {
      await postJson("/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/improvised",
        {playerKey, turnId, targets:JSON.stringify([target.id])}, {objectName:data.get("objectName"), mode});
      done?.();
    } catch (error) {
      fail(error instanceof Error ? error.message : "Could not propose the attack.");
    } finally {
      await reload();
      wait(false);
    }
  }}>
    <fieldset disabled={disabled || busy}>
      <legend>Improvised weapon</legend>
      <ObjectFields mode={mode} change={change} />
      <small>Uses one attack after the DM confirms the object and damage or chooses an equivalent weapon.
        Use the regular weapon attack for a designed throw.</small>
      <Targets multi={false} creatures={creatures} ids={ids} pick={pick} mentions={mentions} />
      <button type="submit" disabled={!target}>Send for DM ruling</button>
      {error && <small role="alert">{error}</small>}
    </fieldset>
  </form>;
}

export function ObjectRuling({proposed, opportunity, underwater}: {proposed?: Mode; opportunity?: boolean; underwater: boolean}) {
  const [mode, change] = useState<Mode>(proposed ?? "melee");
  const [options, load] = useState<Options>();
  const [failed, fail] = useState(false);
  const [choice, choose] = useState("");
  const [feet, measure] = useState("");
  useEffect(() => {
    fetch("/api/improvised-options").then(r => {
      if (!r.ok) throw new Error();
      return r.json();
    }).then(load).catch(() => fail(true));
  }, []);
  const weapons = options?.weapons.filter(w => w.mode === mode);
  const equivalent = weapons?.find(w => w.id === choice);
  const maximum = equivalent?.maximum ?? (mode === "throw" ? 60 : 5);
  const normal = equivalent?.normal ?? (mode === "throw" ? 20 : undefined);
  return <>
    {!proposed && <ObjectFields mode={mode} opportunity={opportunity}
      change={m => {change(m); choose(""); measure("");}} />}
    <small>Confirm the object is available, hands are free to use it and any ammunition is supplied.
      {opportunity && " The object must already be wielded."}</small>
    <label>Improvised ruling <select name="objectRuling" required value={choice}
      onChange={e => {choose(e.target.value); measure("");}}>
      <option value="">{failed ? "Could not load rulings" : "Choose damage or an equivalent"}</option>
      {mode !== "shoot" && <optgroup label={"1d4 + " + (mode === "throw" ? "Dexterity" : "Strength")}>
        {options?.damage.map(d => <option key={d.id} value={d.id}>{d.label}</option>)}
      </optgroup>}
      <optgroup label="Equivalent weapon">{weapons?.map(w => <option key={w.id} value={w.id}>{w.label}</option>)}</optgroup>
    </select></label>
    <label>Object distance (ft) <input required type="number" name="objectFeet" min={0} max={maximum}
      value={feet} onChange={e => measure(e.target.value)} /></label>
    {choice && <small>{normal ? "Normal " + normal + " ft · Maximum " + maximum + " ft" : "Reach " + maximum + " ft"}
      {feet && Number(feet) > maximum ? " · Out of range" : normal && feet && Number(feet) > normal
        ? underwater ? " · Automatic miss" : " · Long range Disadvantage" : normal && underwater ? " · Disadvantage" : ""}</small>}
  </>;
}

export function objectStrike(data: FormData) {
  if (!data.has("objectRuling")) return {};
  const distanceFeet = Number(data.get("objectFeet"));
  return {improvised: {objectName:data.get("objectName"), mode:data.get("objectMode") ?? "melee", ruling:data.get("objectRuling")},
    distanceFeet, withinFiveFeet:distanceFeet <= 5};
}
